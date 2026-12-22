import logging

from fastapi import APIRouter, Depends, HTTPException

from auth.context import user_scope
from auth.deps import current_user
from auth.users import User, touch_user
from models.schemas import HistoryIndexRequest
from retrieval.ingest import ingest_user_history
from retrieval.store import get_store

logger = logging.getLogger("ai_assistant.api.history")
router = APIRouter(prefix="/history", tags=["email history"])


@router.get("/status")
def history_status(user: User = Depends(current_user)):
    return {"user_id": user.id, "indexed_chunks": get_store().count(user.id)}


@router.post("/index")
def history_index(req: HistoryIndexRequest, user: User = Depends(current_user)):
    """Index a bounded set of recent Gmail messages for personal-history search."""
    if user.is_guest:
        raise HTTPException(
            status_code=403,
            detail="Sign in with Google to index your email.",
        )
    try:
        touch_user(user.id)
        with user_scope(user.id):
            stats = ingest_user_history(
                user.id,
                max_messages=req.max_messages,
                query=req.query,
                reindex=req.reindex,
            )
        return {"status": "ok", **stats}
    except RuntimeError as exc:
        logger.warning("history index failed for user=%s: %s", user.id, exc)
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception:
        logger.exception("history index crashed for user=%s", user.id)
        raise HTTPException(status_code=500, detail="History indexing failed.")
