import secrets
from datetime import datetime, timezone
from urllib.parse import quote

from fastapi import APIRouter, Depends, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.deps import get_current_user
from app.models import User
from app.services import strava as strava_service
from app.services.oauth_state import consume_state, save_state
from app.services.session import create_session

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _frontend_error(code: str) -> RedirectResponse:
    return RedirectResponse(f"{settings.frontend_url}/?error={quote(code)}")


@router.get("/strava")
async def strava_login():
    if not settings.strava_client_id or not settings.strava_client_secret:
        return _frontend_error("strava_not_configured")

    state = secrets.token_urlsafe(16)
    save_state(state)
    return RedirectResponse(strava_service.authorize_url(state))


@router.get("/strava/callback")
async def strava_callback(code: str, state: str, db: Session = Depends(get_db)):
    if not consume_state(state):
        return _frontend_error("invalid_oauth_state")

    try:
        token_data = await strava_service.exchange_code(code)
    except Exception:
        return _frontend_error("strava_token_exchange_failed")

    athlete = token_data["athlete"]
    athlete_id = athlete["id"]

    user = db.query(User).filter(User.strava_athlete_id == athlete_id).first()
    if not user:
        user = User(
            email=athlete.get("email"),
            strava_athlete_id=athlete_id,
        )
        db.add(user)

    user.strava_access_token = token_data["access_token"]
    user.strava_refresh_token = token_data["refresh_token"]
    user.strava_expires_at = datetime.fromtimestamp(token_data["expires_at"], tz=timezone.utc)
    if not user.email:
        user.email = athlete.get("email")
    db.commit()
    db.refresh(user)

    session_token = create_session(db, user)
    response = RedirectResponse(f"{settings.frontend_url}/activities")
    response.set_cookie(
        key="pathposter_session",
        value=session_token,
        httponly=True,
        samesite="lax",
        max_age=60 * 60 * 24 * 30,
        path="/",
    )
    return response


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return {
        "id": str(user.id),
        "email": user.email,
        "strava_athlete_id": user.strava_athlete_id,
    }


@router.post("/logout")
def logout(response: Response, user: User = Depends(get_current_user)):
    response.delete_cookie("pathposter_session", path="/")
    return {"ok": True}
