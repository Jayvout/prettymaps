from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from app.config import settings
from app.db import SessionLocal
from app.models import Activity, Render
from app.renderer.prettymaps_render import render_poster
from app.workers.celery_app import celery_app


@celery_app.task(name="render_poster_task", bind=True)
def render_poster_task(self, render_id: str):
    db = SessionLocal()
    try:
        render = db.get(Render, UUID(render_id))
        if not render:
            return {"error": "render not found"}

        render.status = "processing"
        render.updated_at = datetime.now(timezone.utc)
        db.commit()

        activity = db.get(Activity, render.activity_id)
        if not activity or not activity.route_points:
            render.status = "failed"
            render.error = "Activity missing route data"
            db.commit()
            return {"error": render.error}

        points = activity.route_points.get("latlng", [])
        out_dir = settings.storage_dir / "renders" / str(render.id)
        preview_path = out_dir / "preview.png"

        render_poster(
            center_lat=activity.center_lat,
            center_lon=activity.center_lon,
            radius_km=activity.radius_km or 0.75,
            route_points=points,
            preset=render.preset,
            route_color=render.route_color,
            route_width=render.route_width,
            output_path=preview_path,
            prettymaps_path=settings.prettymaps_path,
            dpi=120,
        )

        render.preview_path = str(preview_path)
        render.status = "ready"
        render.error = None
        render.updated_at = datetime.now(timezone.utc)
        db.commit()
        return {"status": "ready", "preview_path": str(preview_path)}
    except Exception as exc:  # noqa: BLE001 — surface in DB for debugging
        db.rollback()
        render = db.get(Render, UUID(render_id))
        if render:
            render.status = "failed"
            render.error = str(exc)[:2000]
            render.updated_at = datetime.now(timezone.utc)
            db.commit()
        raise
    finally:
        db.close()
