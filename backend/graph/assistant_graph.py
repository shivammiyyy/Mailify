import json
import logging
from pathlib import Path
from typing import Any

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, StateGraph
from langgraph.types import interrupt

from config import settings
from graph.nodes import (
    build_approval_payload,
    complete_task_node,
    create_task_node,
    detect_intent,
    handle_remember_preference,
    list_tasks_node,
    policy_check,
    prepare_calendar_event_draft,
    prepare_daily_briefing,
    prepare_email_draft,
    prepare_email_send,
    prepare_event_delete,
    prepare_meeting_prep,
    prepare_reply_to_unread_email,
    prepare_task_from_message,
    respond_calendar_today,
    respond_conflict_suggestion,
    respond_daily_briefing,
    respond_email_summary,
    respond_history,
    respond_meeting_prep,
    respond_policy_result,
    respond_chat,
    select_unread_email,
)
from graph.state import AssistantState
from graph.tools import (
    check_calendar_conflicts_tool,
    create_calendar_event_tool,
    create_email_draft_tool,
    create_email_reply_draft_tool,
    delete_event_tool,
    fetch_calendar_today,
    fetch_email_summary,
    fetch_selected_email_tool,
    fetch_upcoming_events_tool,
    retrieve_history_tool,
    send_email_tool,
)

logger = logging.getLogger("ai_assistant.graph")
GRAPH_DEFINITION_PATH = Path(__file__).with_name("agentGraph.json")


def approval_node(state: AssistantState) -> AssistantState:
    payload = state.get("approval_payload", {})
    decision = interrupt({"message": "Approve this action?", "payload": payload})

    if not isinstance(decision, dict):
        return {
            "reply": "Approval response invalid.",
            "approved": False,
            "tool_used": "approval",
        }

    approved = bool(decision.get("approved", False))
    if not approved:
        return {
            "reply": "Action rejected. No action was taken.",
            "approved": False,
            "tool_used": "approval",
        }

    return {"approved": True, "tool_used": "approval"}


def route_intent(state: AssistantState) -> str:
    intent = state.get("intent", "chat")
    routes = {
        "remember_preference": "remember_node",
        "draft_email": "prepare_draft",
        "reply_to_unread_email": "select_unread_email",
        "draft_calendar_event": "prepare_calendar_draft",
        "email_summary": "email_tool",
        "daily_briefing": "email_tool",
        "calendar_today": "calendar_tool",
        "create_task": "prepare_task",
        "list_tasks": "list_tasks",
        "complete_task": "complete_task",
        "meeting_prep": "upcoming_events_tool",
        "send_email": "prepare_send",
        "delete_calendar_event": "upcoming_events_for_delete",
        "search_history": "retrieve_history",
    }
    return routes.get(intent, "chat_response")


def route_after_policy(state: AssistantState) -> str:
    decision = state.get("policy_decision", "")
    action_type = state.get("action_type", "")

    if decision == "allow":
        actions = {
            "email_draft": "create_draft",
            "email_reply_draft": "create_reply_draft",
            "calendar_create": "create_calendar_event",
            "email_send": "send_email",
            "calendar_delete": "delete_event",
        }
        return actions.get(action_type, "policy_response")
    if decision == "require_approval":
        return "build_approval"
    return "policy_response"


def route_after_approval(state: AssistantState) -> str:
    if not state.get("approved"):
        return "end_rejected"

    actions = {
        "email_draft": "create_draft",
        "email_reply_draft": "create_reply_draft",
        "calendar_create": "create_calendar_event",
        "email_send": "send_email",
        "calendar_delete": "delete_event",
    }
    return actions.get(state.get("action_type", ""), "end_rejected")


def route_after_conflict_check(state: AssistantState) -> str:
    return "policy_check"


def route_after_email_tool(state: AssistantState) -> str:
    return "calendar_tool" if state.get("intent") == "daily_briefing" else "email_response"


def route_after_calendar_tool(state: AssistantState) -> str:
    return (
        "prepare_daily_briefing"
        if state.get("intent") == "daily_briefing"
        else "calendar_response"
    )


def _default_checkpointer():
    """Use durable Postgres checkpoints in production and memory locally."""
    if not settings.is_postgres:
        return InMemorySaver()

    from langgraph.checkpoint.postgres import PostgresSaver
    from psycopg_pool import ConnectionPool

    dsn = settings.database_url.replace("postgresql+psycopg://", "postgresql://")
    pool = ConnectionPool(
        conninfo=dsn,
        max_size=10,
        kwargs={"autocommit": True},
        open=True,
    )
    saver = PostgresSaver(pool)
    saver.setup()
    logger.info("using PostgresSaver for graph checkpoints")
    return saver


def _load_graph_definition() -> dict[str, Any]:
    try:
        with GRAPH_DEFINITION_PATH.open(encoding="utf-8") as file:
            definition = json.load(file)
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Unable to load agent graph definition: {exc}") from exc

    if not isinstance(definition, dict):
        raise ValueError("agentGraph.json must contain a JSON object")
    if not isinstance(definition.get("version"), str):
        raise ValueError("agentGraph.json must declare a string version")
    return definition


def build_graph(checkpointer=None):
    node_handlers = {
        "detect_intent": detect_intent,
        "handle_remember_preference": handle_remember_preference,
        "prepare_email_draft": prepare_email_draft,
        "select_unread_email": select_unread_email,
        "fetch_selected_email_tool": fetch_selected_email_tool,
        "prepare_reply_to_unread_email": prepare_reply_to_unread_email,
        "prepare_calendar_event_draft": prepare_calendar_event_draft,
        "policy_check": policy_check,
        "build_approval_payload": build_approval_payload,
        "respond_policy_result": respond_policy_result,
        "approval_node": approval_node,
        "create_email_draft_tool": create_email_draft_tool,
        "create_email_reply_draft_tool": create_email_reply_draft_tool,
        "create_calendar_event_tool": create_calendar_event_tool,
        "fetch_email_summary": fetch_email_summary,
        "fetch_calendar_today": fetch_calendar_today,
        "check_calendar_conflicts_tool": check_calendar_conflicts_tool,
        "respond_chat": respond_chat,
        "respond_email_summary": respond_email_summary,
        "respond_calendar_today": respond_calendar_today,
        "respond_conflict_suggestion": respond_conflict_suggestion,
        "prepare_daily_briefing": prepare_daily_briefing,
        "respond_daily_briefing": respond_daily_briefing,
        "prepare_task_from_message": prepare_task_from_message,
        "create_task_node": create_task_node,
        "list_tasks_node": list_tasks_node,
        "complete_task_node": complete_task_node,
        "fetch_upcoming_events_tool": fetch_upcoming_events_tool,
        "prepare_meeting_prep": prepare_meeting_prep,
        "respond_meeting_prep": respond_meeting_prep,
        "prepare_email_send": prepare_email_send,
        "send_email_tool": send_email_tool,
        "prepare_event_delete": prepare_event_delete,
        "delete_event_tool": delete_event_tool,
        "retrieve_history_tool": retrieve_history_tool,
        "respond_history": respond_history,
    }
    routers = {
        "route_intent": route_intent,
        "route_after_policy": route_after_policy,
        "route_after_approval": route_after_approval,
        "route_after_conflict_check": route_after_conflict_check,
        "route_after_email_tool": route_after_email_tool,
        "route_after_calendar_tool": route_after_calendar_tool,
    }

    definition = _load_graph_definition()
    nodes = definition.get("nodes", [])
    if not isinstance(nodes, list) or any(
        not isinstance(node, dict)
        or not isinstance(node.get("id"), str)
        or not isinstance(node.get("handler"), str)
        for node in nodes
    ):
        raise ValueError("agentGraph.json nodes must define string ids and handlers")

    node_ids = {node["id"] for node in nodes}
    if len(node_ids) != len(nodes):
        raise ValueError("agentGraph.json contains an invalid or duplicate node id")

    entry_point = definition.get("entry_point")
    if entry_point not in node_ids:
        raise ValueError(f"Graph entry point {entry_point!r} is not a declared node")

    graph = StateGraph(AssistantState)
    for node in nodes:
        handler_name = node.get("handler")
        if handler_name not in node_handlers:
            raise ValueError(f"Unknown graph node handler: {handler_name!r}")
        graph.add_node(node["id"], node_handlers[handler_name])

    edges = definition.get("edges", [])
    conditional_edges = definition.get("conditional_edges", [])
    if not isinstance(edges, list) or not isinstance(conditional_edges, list):
        raise ValueError("agentGraph.json edges and conditional_edges must be arrays")

    for edge in edges:
        if not isinstance(edge, dict):
            raise ValueError(f"Invalid graph edge: {edge!r}")
        source, target = edge.get("from"), edge.get("to")
        if not isinstance(source, str) or not isinstance(target, str):
            raise ValueError(f"Graph edge endpoints must be strings: {edge!r}")
        if source not in node_ids or target not in node_ids | {"__end__"}:
            raise ValueError(f"Graph edge references an unknown node: {edge!r}")
        graph.add_edge(source, END if target == "__end__" else target)

    for edge in conditional_edges:
        if not isinstance(edge, dict):
            raise ValueError(f"Invalid conditional graph edge: {edge!r}")
        source, router_name = edge.get("from"), edge.get("router")
        paths = edge.get("paths", {})
        if not isinstance(source, str) or source not in node_ids:
            raise ValueError(f"Conditional graph edge has unknown source: {source!r}")
        if not isinstance(router_name, str) or router_name not in routers:
            raise ValueError(f"Unknown graph router: {router_name!r}")
        if not isinstance(paths, dict) or not paths or any(
            not isinstance(label, str)
            or not isinstance(target, str)
            or target not in node_ids | {"__end__"}
            for label, target in paths.items()
        ):
            raise ValueError(f"Conditional graph edge has invalid paths: {edge!r}")
        path_map = {
            label: END if target == "__end__" else target
            for label, target in paths.items()
        }
        graph.add_conditional_edges(source, routers[router_name], path_map)

    graph.set_entry_point(entry_point)
    logger.info(
        "loaded agent graph v%s with %d nodes",
        definition["version"],
        len(nodes),
    )
    return graph.compile(checkpointer=checkpointer or _default_checkpointer())
