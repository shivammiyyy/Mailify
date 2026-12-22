import logging

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from api.services.chat import (
    approval_command,
    build_chat_response,
    run_graph,
    sse,
    thread_id,
)
from api.services.runtime import graph
from auth.context import user_scope
from auth.deps import current_user
from auth.users import User
from models.schemas import ApprovalRequest, ChatRequest, ChatResponse

logger = logging.getLogger("ai_assistant.api.chat")
router = APIRouter(prefix="/chat", tags=["chat"])
_STREAMING_NODES = {"chat_response", "history_response"}


@router.post("", response_model=ChatResponse)
def chat(req: ChatRequest, user: User = Depends(current_user)):
    result = run_graph(
        user,
        req.user_id,
        {"user_id": user.id, "message": req.message},
    )
    logger.debug("graph result: %s", result)
    return build_chat_response(result)


@router.post("/stream")
def chat_stream(req: ChatRequest, user: User = Depends(current_user)):
    """Stream assistant text as SSE and send the final response as one event."""
    config = {"configurable": {"thread_id": thread_id(user, req.user_id)}}

    def generate():
        final_state: dict = {}
        try:
            with user_scope(user.id):
                for mode, chunk in graph.stream(
                    {"user_id": user.id, "message": req.message},
                    config=config,
                    stream_mode=["messages", "values"],
                ):
                    if mode == "messages":
                        message, metadata = chunk
                        if metadata.get("langgraph_node") in _STREAMING_NODES:
                            token = getattr(message, "content", "")
                            if token:
                                yield sse({"type": "token", "content": token})
                    elif mode == "values":
                        final_state = chunk
        except RuntimeError as exc:
            logger.warning("stream runtime error for user=%s: %s", user.id, exc)
            yield sse(
                {
                    "type": "final",
                    **ChatResponse(
                        reply=str(exc), intent="error", requires_approval=False
                    ).model_dump(),
                }
            )
            return
        except Exception:
            logger.exception("stream failed for user=%s", user.id)
            yield sse(
                {
                    "type": "final",
                    **ChatResponse(
                        reply="Something went wrong. Please try again.",
                        intent="error",
                        requires_approval=False,
                    ).model_dump(),
                }
            )
            return

        snapshot = graph.get_state(config)
        if snapshot.tasks:
            interrupts = [item for task in snapshot.tasks for item in (task.interrupts or [])]
            if interrupts:
                final_state = {**final_state, "__interrupt__": interrupts}

        yield sse({"type": "final", **build_chat_response(final_state).model_dump()})

    return StreamingResponse(generate(), media_type="text/event-stream")


@router.post("/approve", response_model=ChatResponse)
def chat_approve(req: ApprovalRequest, user: User = Depends(current_user)):
    result = run_graph(
        user,
        req.user_id,
        approval_command(req.approved),
    )
    logger.debug("approval result: %s", result)
    return ChatResponse(
        reply=result.get("reply", "Approval handled."),
        intent=result.get("intent", "approval"),
        tool_used=result.get("tool_used"),
        requires_approval=False,
        approval_payload=None,
    )
