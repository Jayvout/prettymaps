from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user
from app.models import Activity, User
from app.services import strava as strava_service

router = APIRouter(prefix="/api/activities", tags=["activities"])


@router.post("/sync")
async def sync_activities(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    access_token = await strava_service.get_valid_access_token(user)
    db.commit()

    raw = await strava_service.fetch_activities(access_token, per_page=30)
    synced = 0

    for item in raw:
        strava_id = item["id"]
        existing = (
            db.query(Activity)
            .filter(Activity.user_id == user.id, Activity.strava_activity_id == strava_id)
            .first()
        )
        if existing and existing.route_points:
            continue

        latlng = await strava_service.fetch_activity_streams(access_token, strava_id)
        if len(latlng) < 2:
            continue

        center_lat, center_lon, radius_km, simplified = strava_service.compute_route_metadata(latlng)

        if existing:
            existing.name = item.get("name", "Activity")
            existing.sport_type = item.get("sport_type")
            existing.distance_m = item.get("distance")
            existing.moving_time_s = item.get("moving_time")
            existing.start_date = datetime.fromisoformat(
                item["start_date"].replace("Z", "+00:00")
            )
            existing.center_lat = center_lat
            existing.center_lon = center_lon
            existing.radius_km = radius_km
            existing.route_points = {"latlng": simplified}
            existing.synced_at = datetime.now(timezone.utc)
        else:
            db.add(
                Activity(
                    user_id=user.id,
                    strava_activity_id=strava_id,
                    name=item.get("name", "Activity"),
                    sport_type=item.get("sport_type"),
                    distance_m=item.get("distance"),
                    moving_time_s=item.get("moving_time"),
                    start_date=datetime.fromisoformat(
                        item["start_date"].replace("Z", "+00:00")
                    ),
                    center_lat=center_lat,
                    center_lon=center_lon,
                    radius_km=radius_km,
                    route_points={"latlng": simplified},
                )
            )
        synced += 1

    db.commit()
    return {"synced": synced, "fetched": len(raw)}


@router.get("")
def list_activities(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = (
        db.query(Activity)
        .filter(Activity.user_id == user.id)
        .order_by(Activity.start_date.desc().nullslast())
        .limit(50)
        .all()
    )
    return [
        {
            "id": str(a.id),
            "strava_activity_id": a.strava_activity_id,
            "name": a.name,
            "sport_type": a.sport_type,
            "distance_m": a.distance_m,
            "moving_time_s": a.moving_time_s,
            "start_date": a.start_date.isoformat() if a.start_date else None,
            "has_route": bool(a.route_points),
            "center_lat": a.center_lat,
            "center_lon": a.center_lon,
        }
        for a in rows
    ]


@router.get("/{activity_id}")
def get_activity(
    activity_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        aid = UUID(activity_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid activity id") from exc
    activity = db.get(Activity, aid)
    if not activity or activity.user_id != user.id:
        raise HTTPException(status_code=404, detail="Activity not found")
    return {
        "id": str(activity.id),
        "name": activity.name,
        "sport_type": activity.sport_type,
        "distance_m": activity.distance_m,
        "moving_time_s": activity.moving_time_s,
        "start_date": activity.start_date.isoformat() if activity.start_date else None,
        "radius_km": activity.radius_km,
        "has_route": bool(activity.route_points),
    }
