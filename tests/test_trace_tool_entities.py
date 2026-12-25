"""Tool calls of a Microsoft Copilot harness agent: it sends no planner events, but a toolCall entity on its
progress (typing) activities. The shapes are the ones CSE-Copilot sent (examples/copilot)."""

from microsoft_agents.activity import Activity

from csevals import checks_tools, trace

STARTED = {
    "type": "toolCall",
    "toolCallId": "call-1",
    "toolName": "CSEGetorderstatus",
    "toolDisplayName": "CSE Get order status",
    "componentSchemaName": "contoso_copilot.tool.CSEGetorderstatus_j-d",
    "toolCategory": "Flow",
    "status": "started",
    "filledParameters": {"text": "1001"},
}


def tool_entity(more):
    """The order tool's toolCall entity, with more fields (like its status) changed or added."""
    entity = dict(STARTED)
    for key in more:
        entity[key] = more[key]
    return entity


def test_each_tool_call_entity_pair_becomes_one_call():
    finished = tool_entity({"status": "completed", "durationMs": 1968, "result": '{"status":"Shipped"}'})
    search = {"type": "toolCall", "toolCallId": "call-2", "toolName": "web_search", "status": "started"}
    replies = [
        {"type": "typing", "text": "Calling CSE Get order status...", "entities": [STARTED]},
        {"type": "typing", "text": "CSE Get order status completed", "entities": [finished]},
        {"type": "typing", "text": "Calling web_search...", "entities": [search]},
        {"type": "message", "text": "Order 1001 has shipped."},
    ]
    for activity in replies:
        Activity.model_validate(activity)  # every made-up activity has the SDK's shape
    turns = [{"note": "open a new chat", "sent": None, "replies": []}]
    turns.append({"note": "type 'What's the status of order 1001?'", "sent": None, "replies": replies})
    result = trace.build_trace(turns)
    calls = result["tool_calls"]

    assert len(calls) == 2
    assert calls[0]["short_name"] == "CSEGetorderstatus"
    assert calls[0]["name"] == "contoso_copilot.tool.CSEGetorderstatus_j-d"
    assert calls[0]["arguments"] == {"text": "1001"}
    assert calls[0]["state"] == "completed"
    assert calls[0]["execution_s"] == 1.97
    assert calls[0]["observation"] == '{"status":"Shipped"}'
    assert calls[0]["finished_turn"] == 1
    # A knowledge search has no component of its own; this one never said it finished.
    assert calls[1]["name"] == "web_search"
    assert calls[1]["state"] == "started"
    assert calls[1]["finished_turn"] is None

    # So the plain tool checks work as they do for a standard harness agent's planner.
    assert checks_tools.tools_all("CSEGetorderstatus", result)[0] == "pass"
    assert checks_tools.tool_args("CSEGetorderstatus.text=1001", result)[0] == "pass"
    assert checks_tools.tool_outcome("CSEGetorderstatus=completed", result)[0] == "pass"
