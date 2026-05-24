from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.deps import get_current_user
from app.models import Activity, Render, User
from app.workers.tasks import render_poster_task

router = APIRouter(prefix="/api/renders", tags=["renders"])

# minimal is most reliable for sparse OSM (trails); default needs the highway-column fix in prettymaps
PRESETS = ["minimal", "default", "heerhugowaard", "barcelona", "tijuca", "macao"]


class CreateRenderRequest(BaseModel):
    activity_id: str
    preset: str = "default"
    route_color: str = "#FF5E5B"
    route_width: float = Field(default=2.5, ge=0.5, le=8.0)


@router.get("/presets")
def list_presets():
    return {"presets": PRESETS}


@router.post("")
def create_render(
    body: CreateRenderRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if body.preset not in PRESETS:
        raise HTTPException(status_code=400, detail=f"Unknown preset. Choose from: {PRESETS}")

    activity = db.get(Activity, UUID(body.activity_id))
    if not activity or activity.user_id != user.id:
        raise HTTPException(status_code=404, detail="Activity not found")
    if not activity.route_points:
        raise HTTPException(status_code=400, detail="Activity has no GPS route")

    render = Render(
        user_id=user.id,
        activity_id=activity.id,
        preset=body.preset,
        route_color=body.route_color,
        route_width=body.route_width,
        status="queued",
    )
    db.add(render)
    db.commit()
    db.refresh(render)

    render_poster_task.delay(str(render.id))

    return {"id": str(render.id), "status": render.status}


@router.get("/{render_id}")
def get_render(
    render_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    render = db.get(Render, UUID(render_id))
    if not render or render.user_id != user.id:
        raise HTTPException(status_code=404, detail="Render not found")

    preview_url = None
    if render.status == "ready" and render.preview_path:
        # Relative path works with Next.js /api rewrite in dev
        preview_url = f"/api/renders/{render.id}/preview.png"

    return {
        "id": str(render.id),
        "activity_id": str(render.activity_id),
        "preset": render.preset,
        "route_color": render.route_color,
        "route_width": render.route_width,
        "status": render.status,
        "preview_url": preview_url,
        "error": render.error,
        "created_at": render.created_at.isoformat() if render.created_at else None,
    }


@router.get("/{render_id}/preview.png")
def download_preview(
    render_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    render = db.get(Render, UUID(render_id))
    if not render or render.user_id != user.id:
        raise HTTPException(status_code=404, detail="Render not found")
    if not render.preview_path or not Path(render.preview_path).exists():
        raise HTTPException(status_code=404, detail="Preview not ready")

    return FileResponse(render.preview_path, media_type="image/png")


@router.post("/{render_id}/export")
def export_hd_stub(
    render_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Stripe integration stub — returns not-implemented for MVP."""
    render = db.get(Render, UUID(render_id))
    if not render or render.user_id != user.id:
        raise HTTPException(status_code=404, detail="Render not found")
    if render.status != "ready":
        raise HTTPException(status_code=400, detail="Render not ready")

    return {
        "status": "not_implemented",
        "message": "HD export + Stripe checkout coming soon. Use preview PNG for now.",
        "render_id": str(render.id),
    }
