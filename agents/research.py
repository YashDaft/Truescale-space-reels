"""Step 1: research. The model calls the MCP tools; code collects every fact they return."""

import asyncio
import json
import re

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage

from agents.prompts import RESEARCH
from agents.tools import ToolError

MAX_ROUNDS = 10  # rounds of tool calls before the researcher must stop


def collect(result: dict, found: dict, names: dict, context: list) -> None:
    """Takes every fact, digit-containing name and text value out of one tool result."""
    groups = [result, *result.get("approaches", [])]
    for group in groups:
        for fact in group.get("facts", []):
            found[fact["key"]] = fact
        for name_field, key_field in (("name", "name_key"), ("designation", "designation_key")):
            name, key = group.get(name_field), group.get(key_field)
            if name and key and re.search(r"\d", name):
                names[key] = name
        for field, value in group.get("text_values", {}).items():
            context.append(f"{group.get('name', '')}: {field} = {value}")


async def run_research(topic: str, writer, open_tools) -> dict:
    found, names, context = {}, {}, []
    calls = 0
    async with open_tools() as box:
        model = writer.bind_tools(box.tools)
        messages = [SystemMessage(RESEARCH.format(topic=topic)), HumanMessage("Start researching.")]
        reply = None
        for _ in range(MAX_ROUNDS):
            reply = await model.ainvoke(messages)
            calls += 1
            messages.append(reply)
            if not reply.tool_calls:
                break
            for call in reply.tool_calls:
                try:
                    result = await box.call(call["name"], call["args"])
                    collect(result, found, names, context)
                    content = json.dumps(result)
                except ToolError as error:
                    content = f"Error: {error}"
                messages.append(ToolMessage(content=content, tool_call_id=call["id"]))

    summary = reply.text if reply is not None and not reply.tool_calls else ""
    return {"found": found, "names": names, "context": context, "summary": summary, "calls": calls}


def research(state: dict, models, open_tools) -> dict:
    # The MCP clients are async; this step runs them in its own event loop
    result = asyncio.run(run_research(state["topic"], models.writer, open_tools))
    update = {
        "found": result["found"],
        "names": result["names"],
        "context": result["context"],
        "summary": result["summary"],
        "model_calls": state.get("model_calls", 0) + result["calls"],
    }
    if not result["found"]:
        update["status"] = "stopped"
        update["stop_reason"] = "No official data was found for this topic. " + result["summary"]
    return update
