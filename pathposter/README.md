# PathPoster MVP

Minimal vertical slice: **Strava OAuth → sync activity → Celery + PrettyMaps render → preview PNG**.

## Architecture

```mermaid
flowchart LR
  Browser[Next.js :3000]
  API[FastAPI :8000]
  Worker[Celery worker]
  Redis[(Redis)]
  PG[(PostgreSQL)]
  FS[./storage/renders]

  Browser -->|cookie session| API
  API --> PG
  API -->|enqueue| Redis
  Redis --> Worker
  Worker -->|prettymaps.plot| FS
  Worker --> PG
  Browser -->|poll GET /renders/id| API
  API -->|FileResponse| FS
```

## Monorepo layout

```
pathposter/
├── docker-compose.yml
├── .env.example
├── storage/                 # local render output
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── db/init.sql
│   └── app/
│       ├── main.py
│       ├── config.py
│       ├── models.py
│       ├── deps.py
│       ├── routers/         # auth, activities, renders
│       ├── services/        # strava, session
│       ├── renderer/        # prettymaps_render.py
│       └── workers/         # celery + tasks
└── frontend/
    └── app/                 # Next.js pages
```

## API routes

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/health` | No | Health check |
| GET | `/api/auth/strava` | No | Redirect to Strava OAuth |
| GET | `/api/auth/strava/callback` | No | OAuth callback, set session cookie |
| GET | `/api/auth/me` | Yes | Current user |
| POST | `/api/auth/logout` | Yes | Clear session |
| POST | `/api/activities/sync` | Yes | Fetch Strava activities + lat/lng streams |
| GET | `/api/activities` | Yes | List synced activities |
| GET | `/api/activities/{id}` | Yes | Activity detail |
| GET | `/api/renders/presets` | No | Available PrettyMaps presets |
| POST | `/api/renders` | Yes | Queue render job |
| GET | `/api/renders/{id}` | Yes | Render status + preview URL |
| GET | `/api/renders/{id}/preview.png` | Yes | Download preview image |
| POST | `/api/renders/{id}/export` | Yes | HD export stub (Stripe later) |

## Celery task flow

1. `POST /api/renders` inserts `renders` row (`status=queued`), calls `render_poster_task.delay(id)`.
2. Worker sets `processing`, loads activity `route_points`, calls `render_poster()`.
3. `render_poster()` runs `prettymaps.plot((lat, lon), preset=..., radius=...)`, overlays route on `ax`, saves PNG to `storage/renders/{id}/preview.png`.
4. Worker sets `status=ready`, `preview_path=...`.
5. Frontend polls `GET /api/renders/{id}` every 2s until `ready` or `failed`.

## Environment variables

Copy `.env.example` → `.env`:

| Variable | Required | Description |
|----------|----------|-------------|
| `STRAVA_CLIENT_ID` | Yes | From [Strava API settings](https://www.strava.com/settings/api) |
| `STRAVA_CLIENT_SECRET` | Yes | Strava app secret |
| `STRAVA_REDIRECT_URI` | Yes | `http://localhost:3000/api/auth/strava/callback` |
| `SESSION_SECRET` | Yes | Random string for session tokens |
| `FRONTEND_URL` | Yes | `http://localhost:3000` |
| `API_PUBLIC_URL` | Yes | `http://localhost:8000` (used in preview URLs) |
| `DATABASE_URL` | Docker auto | Postgres connection |
| `REDIS_URL` | Docker auto | Celery broker |
| `STORAGE_PATH` | Yes | `./storage` |
| `PRETTYMAPS_PATH` | Yes | Path to prettymaps repo root (parent of `prettymaps/` package) |

**Strava app setup:** Authorization Callback Domain = `localhost`. Redirect URI must be `http://localhost:3000/api/auth/strava/callback` (port **3000**, not 8000) so the session cookie is set on the same origin as the web app.

## Local development

### Fastest path to demo (Docker)

```bash
cd pathposter
cp .env.example .env
# Edit .env with Strava credentials

docker compose up --build
```

- Web: http://localhost:3000  
- API: http://localhost:8000/docs  

Flow: Sign in with Strava → Activities → Sync → Create poster → Generate (wait 1–3 min first render) → Download PNG.

### Without Docker (3 terminals)

**Terminal 1 — infra**

```bash
docker compose up db redis
```

**Terminal 2 — API + worker**

```bash
cd pathposter/backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export $(grep -v '^#' ../.env | xargs)
export PRETTYMAPS_PATH=../..   # prettymaps repo root
export PYTHONPATH=.
uvicorn app.main:app --reload --port 8000
# separate shell:
celery -A app.workers.celery_app worker --loglevel=info
```

**Terminal 3 — frontend**

```bash
cd pathposter/frontend
npm install
NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev
```

Initialize DB (first time):

```bash
psql postgresql://pathposter:pathposter@localhost:5432/pathposter -f backend/db/init.sql
```

## Implementation order (what was built)

1. `docker-compose.yml` + `init.sql` + `.env.example`
2. FastAPI skeleton + SQLAlchemy models
3. Strava OAuth + session cookie
4. Activity sync (streams → `route_points` JSON)
5. Celery worker + `prettymaps_render.py`
6. Render API + file serving + polling
7. Next.js: landing → activities → editor

## Fastest demo tip

First PrettyMaps render downloads OSM data and can take **1–3 minutes**. Use an outdoor run/ride with GPS. Indoor activities have no `latlng` stream and are skipped.

## AGPL note

PrettyMaps is AGPL-3.0. If you ship a hosted renderer, plan source disclosure for users interacting with the service.

## Next steps (not in MVP)

- S3 upload instead of local `storage/`
- Stripe checkout on `POST /renders/{id}/export`
- Redis-backed OAuth state + session store
- HD render at 300 DPI
- Watermark on free tier
