from datetime import datetime, timezone
from urllib.parse import urlencode

import httpx

from app.config import settings

STRAVA_API = "https://www.strava.com/api/v3"
STRAVA_OAUTH = "https://www.strava.com/oauth"


def authorize_url(state: str) -> str:
    params = {
        "client_id": settings.strava_client_id,
        "redirect_uri": settings.strava_redirect_uri,
        "response_type": "code",
        "approval_prompt": "auto",
        "scope": "read,activity:read_all",
        "state": state,
    }
    return f"{STRAVA_OAUTH}/authorize?{urlencode(params)}"


async def exchange_code(code: str) -> dict:
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{STRAVA_OAUTH}/token",
            data={
                "client_id": settings.strava_client_id,
                "client_secret": settings.strava_client_secret,
                "code": code,
                "grant_type": "authorization_code",
            },
        )
        resp.raise_for_status()
        return resp.json()


async def refresh_token(refresh_token: str) -> dict:
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{STRAVA_OAUTH}/token",
            data={
                "client_id": settings.strava_client_id,
                "client_secret": settings.strava_client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
        )
        resp.raise_for_status()
        return resp.json()


def token_expired(expires_at: datetime | None) -> bool:
    if not expires_at:
        return True
    exp = expires_at if expires_at.tzinfo else expires_at.replace(tzinfo=timezone.utc)
    return exp <= datetime.now(timezone.utc)


async def get_valid_access_token(user) -> str:
    """Refresh Strava token if needed. Mutates user in caller's session."""
    if not token_expired(user.strava_expires_at):
        return user.strava_access_token

    data = await refresh_token(user.strava_refresh_token)
    user.strava_access_token = data["access_token"]
    user.strava_refresh_token = data.get("refresh_token", user.strava_refresh_token)
    user.strava_expires_at = datetime.fromtimestamp(data["expires_at"], tz=timezone.utc)
    return user.strava_access_token


async def fetch_activities(access_token: str, page: int = 1, per_page: int = 30) -> list[dict]:
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{STRAVA_API}/athlete/activities",
            headers={"Authorization": f"Bearer {access_token}"},
            params={"page": page, "per_page": per_page},
        )
        resp.raise_for_status()
        return resp.json()


async def fetch_activity_streams(access_token: str, activity_id: int) -> list[list[float]]:
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{STRAVA_API}/activities/{activity_id}/streams",
            headers={"Authorization": f"Bearer {access_token}"},
            params={"keys": "latlng", "key_by_type": "true"},
        )
        if resp.status_code == 404:
            return []
        resp.raise_for_status()
        data = resp.json()
        if isinstance(data, dict) and "latlng" in data:
            return data["latlng"]["data"]
        for item in data:
            if item.get("type") == "latlng":
                return item["data"]
        return []


def compute_route_metadata(latlng: list[list[float]]) -> tuple[float, float, float, list[list[float]]]:
    """Return center_lat, center_lon, radius_km, simplified points."""
    if not latlng:
        raise ValueError("No route points")

    lats = [p[0] for p in latlng]
    lons = [p[1] for p in latlng]
    center_lat = sum(lats) / len(lats)
    center_lon = sum(lons) / len(lons)

    min_lat, max_lat = min(lats), max(lats)
    min_lon, max_lon = min(lons), max(lons)

    # Rough km from bbox (good enough for MVP)
    lat_km = (max_lat - min_lat) * 111.0
    lon_km = (max_lon - min_lon) * 111.0 * max(0.3, abs(center_lat) / 90)
    # Wider radius improves OSM street coverage (trails in sparse areas)
    radius_km = max(0.75, min(2.5, max(lat_km, lon_km) * 0.85 + 0.35))

    # Downsample for storage (max ~500 points)
    step = max(1, len(latlng) // 500)
    simplified = latlng[::step]
    if simplified[-1] != latlng[-1]:
        simplified.append(latlng[-1])

    return center_lat, center_lon, radius_km, simplified
