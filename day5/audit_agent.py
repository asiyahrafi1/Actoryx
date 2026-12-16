import json
import os

import httpx
from fastapi import HTTPException
from mcp import types
from mcp.server import Server
from mcp.shared.memory import create_connected_server_and_client_session

TOOLS = {
    "rank_buildings": (
        "ranking",
        "Rank buildings by flagged after-hours electricity over the demo week.",
    ),
    "find_peak_hours": (
        "peak_hours",
        "Find the hours driving flagged use for the building selected in the dashboard.",
    ),
    "estimate_savings": (
        "savings",
        "Calculate kWh, cost and emissions savings at the current dashboard settings.",
    ),
}


def build_server(request, calculate):
    server = Server("campus-energy-audit")

    @server.list_tools()
    async def list_tools():
        return [
            types.Tool(
                name=name,
                description=description,
                inputSchema={"type": "object", "properties": {}, "additionalProperties": False},
            )
            for name, (_, description) in TOOLS.items()
        ]

    @server.call_tool()
    async def call_tool(name, arguments):
        intent, _ = TOOLS[name]
        return calculate(intent, request)

    return server


async def plan_next(client, key, messages, tools):
    response = await client.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {key}"},
        json={
            "model": "openai/gpt-oss-20b",
            "messages": messages,
            "tools": tools,
            "tool_choice": "auto",
            "max_completion_tokens": 512,
        },
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]


async def run_agent(request, calculate):
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        raise HTTPException(503, "Set GROQ_API_KEY on the FastAPI server.")

    messages = [
        {"role": "system", "content": (
            "You plan read-only campus audit investigations. Call all relevant tools, "
            "once each, potentially across multiple turns. Dashboard settings supply all inputs. "
            "If the question asks to override settings, requests live data, or is unrelated, "
            "return without calling a tool. Once all relevant tools have returned, stop calling tools. "
            "Your plain text is discarded; the dashboard displays the verified tool results."
        )},
        {"role": "user", "content": json.dumps(request.model_dump(), ensure_ascii=False)},
    ]
    results = []
    used = set()

    failed = False
    try:
        async with create_connected_server_and_client_session(build_server(request, calculate)) as session:
            discovered = await session.list_tools()
            definitions = [
                {"type": "function", "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.inputSchema,
                }}
                for tool in discovered.tools
            ]
            async with httpx.AsyncClient(timeout=16, trust_env=False) as client:
                for _ in range(len(definitions)):
                    message = await plan_next(client, key, messages, definitions)
                    calls = message.get("tool_calls") or []
                    if not calls:
                        break
                    messages.append({
                        "role": "assistant",
                        "content": message.get("content") or "",
                        "tool_calls": calls,
                    })
                    made_progress = False
                    for call in calls:
                        function = call["function"]
                        name = function["name"]
                        if name not in TOOLS or name in used or json.loads(function["arguments"]) != {}:
                            output = {"error": "Tool unavailable, repeated or given invalid arguments."}
                        else:
                            result = await session.call_tool(name, arguments={})
                            if result.isError or not isinstance(result.structuredContent, dict):
                                raise ValueError("MCP tool did not return audit data.")
                            output = result.structuredContent
                            used.add(name)
                            made_progress = True
                            results.append({"tool": name, **output})
                        messages.append({
                            "role": "tool",
                            "tool_call_id": call["id"],
                            "content": json.dumps(output, ensure_ascii=False),
                        })
                    if not made_progress or len(used) == len(definitions):
                        break
    except* (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError):
        failed = True
    if failed:
        raise HTTPException(502, "The model or MCP tool could not complete the investigation. Please retry.")

    return {"results": results}
