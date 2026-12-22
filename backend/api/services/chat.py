import json
import logging

from langgraph.types import Command

from api.services.runtime import graph
from auth.context import user_scope
from auth.users import User
from models.schemas import ChatResponse

logger = logging.getLogger("ai_assistant.api.chat")


def thread_id(user: User, conversation_id: str) -> str:
    return f"{user.id}::{conversation_id or 'default'}"


def run_graph(user: User, conversation_id: str, payload) -> dict:
    config = {"configurable": {"thread_id": thread_id(user, conversation_id)}}
    try:
        with user_scope(user.id):
            return graph.invoke(payload, config=config)
    except RuntimeError as exc:
        logger.warning("graph runtime error for user=%s: %s", user.id, exc)
        return {"reply": str(exc), "intent": "error", "tool_used": None}
    except Exception:
        logger.exception("graph failed for user=%s", user.id)
        return {
            "reply": "Something went wrong while handling that request. Please try again.",
            "intent": "error",
            "tool_used": None,
        }


def build_chat_response(result: dict) -> ChatResponse:
    if result.get("approval_required") and result.get("approval_payload"):
        return ChatResponse(
            reply="Approval required before I take this action.",
            intent=result.get("intent", "draft_email"),
            tool_used="approval",
            requires_approval=True,
            approval_payload=result.get("approval_payload"),
        )

    if "__interrupt__" in result:
        interrupts = result["__interrupt__"] or []
        interrupt_value = getattr(interrupts[0], "value", None) if interrupts else None
        return ChatResponse(
            reply="Approval required before I take this action.",
            intent=result.get("intent", "draft_email"),
            tool_used="approval",
            requires_approval=True,
            approval_payload=interrupt_value,
        )

    return ChatResponse(
        reply=result.get("reply", "No reply generated."),
        intent=result.get("intent", "unknown"),
        tool_used=result.get("tool_used"),
        requires_approval=False,
        approval_payload=None,
    )


def sse(data: dict) -> str:
    return f"data: {json.dumps(data)}\n\n"


def approval_command(approved: bool) -> Command:
    return Command(resume={"approved": approved})
