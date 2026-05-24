import hashlib
from datetime import datetime, timezone

from fastapi import Cookie, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Session as DbSession
from app.models import User


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def get_current_user(
    db: Session = Depends(get_db),
    pathposter_session: str | None = Cookie(default=None),
) -> User:
    if not pathposter_session:
        raise HTTPException(status_code=401, detail="Not authenticated")

    token_hash = _hash_token(pathposter_session)
    row = db.query(DbSession).filter(DbSession.token_hash == token_hash).first()
    if not row or row.expires_at.replace(tzinfo=timezone.utc) < datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Session expired")

    user = db.get(User, row.user_id)
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user
