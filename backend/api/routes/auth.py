import logging

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse

from auth import session
from auth.deps import current_user, current_user_optional
from auth.tokens import delete_user_tokens, save_user_tokens
from auth.users import User, create_guest_user, upsert_google_user
from config import settings
from integrations.google_auth import client_id, create_flow

logger = logging.getLogger("ai_assistant.api.auth")
router = APIRouter(prefix="/auth", tags=["authentication"])


def _set_session_cookie(response: Response, user_id: str) -> None:
    response.set_cookie(
        key=session.COOKIE_NAME,
        value=session.issue(user_id),
        httponly=True,
        secure=settings.is_production,
        samesite="lax",
        max_age=session.MAX_AGE_SECONDS,
        path="/",
    )


@router.get("/google/start")
def auth_google_start(request: Request):
    try:
        flow = create_flow()
        authorization_url, state = flow.authorization_url(
            access_type="offline",
            prompt="consent",
            include_granted_scopes="true",
        )
        request.session["oauth_state"] = state
        request.session["code_verifier"] = flow.code_verifier
        return RedirectResponse(authorization_url)
    except Exception:
        logger.exception("google auth start failed")
        raise HTTPException(
            status_code=500, detail="Could not start Google authorization."
        )


@router.get("/google/callback")
def auth_google_callback(request: Request, code: str, state: str):
    try:
        saved_state = request.session.get("oauth_state")
        saved_code_verifier = request.session.get("code_verifier")
        if not saved_state or not saved_code_verifier:
            raise HTTPException(
                status_code=400,
                detail=(
                    "OAuth session expired or missing. Restart sign-in from the "
                    "same site and host where you began."
                ),
            )
        if state != saved_state:
            raise HTTPException(status_code=400, detail="OAuth state mismatch.")

        flow = create_flow(state=saved_state)
        flow.code_verifier = saved_code_verifier
        flow.fetch_token(code=code)
        creds = flow.credentials

        from google.oauth2 import id_token as google_id_token
        from google.auth.transport import requests as google_requests

        info = google_id_token.verify_oauth2_token(
            creds.id_token,
            google_requests.Request(),
            client_id(),
            clock_skew_in_seconds=10,
        )
        user = upsert_google_user(info["sub"], info.get("email"), info.get("name"))
        save_user_tokens(user.id, creds)
        request.session.pop("oauth_state", None)
        request.session.pop("code_verifier", None)

        response = RedirectResponse(f"{settings.frontend_origin}?google_connected=true")
        _set_session_cookie(response, user.id)
        return response
    except HTTPException:
        raise
    except Exception:
        logger.exception("google auth callback failed")
        raise HTTPException(status_code=500, detail="Google authorization failed.")


@router.post("/guest")
def auth_guest(response: Response):
    user = create_guest_user()
    _set_session_cookie(response, user.id)
    return {"id": user.id, "is_guest": True, "email": None, "name": None}


@router.get("/me")
def auth_me(user: User | None = Depends(current_user_optional)):
    if user is None:
        return {"user": None}
    return {
        "user": {
            "id": user.id,
            "email": user.email,
            "name": user.name,
            "is_guest": user.is_guest,
            "google_connected": user.can_use_google,
        }
    }


@router.post("/logout")
def auth_logout(response: Response):
    response.delete_cookie(session.COOKIE_NAME)
    return {"ok": True}


@router.post("/disconnect-google")
def auth_disconnect_google(user: User = Depends(current_user)):
    delete_user_tokens(user.id)
    return {"ok": True}
