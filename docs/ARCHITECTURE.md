# Architecture

## Stack Overview

### Backend

- **Framework**: FastAPI (Python 3.12)
- **ORM**: SQLAlchemy 2.0 with async support
- **Database**: PostgreSQL
- **Migrations**: Alembic
- **Auth**: Argon2 password hashing, JWT (python-jose)
- **HTTP Client**: httpx (for geocoding/routing)
- **Validation**: Pydantic v2

### Frontend

- **Framework**: React 18 with TypeScript
- **Bundler**: Vite
- **Styling**: Tailwind CSS v4
- **Routing**: React Router v7
- **Data Fetching**: TanStack Query v5
- **PWA**: vite-plugin-pwa (Workbox)

### SDK (Phase 2)

- **@mileage-tracker/core**: TypeScript core with PositionProvider interface
- **@mileage-tracker/react**: React components (SaveLocationButton, StartStopButton, AddressTrail)
- **Web Component**: `<mileage-tracker>` custom element

## Data Model

### Phase 1: Standalone Mode

```
┌──────────────┐
│    users     │
├──────────────┤
│ id (uuid)    │
│ email        │
│ password_hash│
│ name         │
│ org_id (fk)  │ ← Phase 2: optional org membership
│ dwell_minutes│ ← Phase 2: user-level dwell override
│ max_save_speed_mph │ ← Phase 2: speed filter threshold
│ apply_speed_filter_to_drove_via │
│ created_at   │
└──────┬───────┘
       │ 1:N
       ▼
┌──────────────┐
│   workdays   │
├──────────────┤
│ id (uuid)    │
│ user_id (fk) │ ← Phase 1 standalone
│ external_user_id │ ← Phase 2 embed
│ date         │ ← unique per user per day
│ started_at   │
│ ended_at     │
└──────┬───────┘
       │ 1:N
       ▼
┌──────────────┐       ┌──────────────┐
│    stops     │       │     legs     │
├──────────────┤       ├──────────────┤
│ id (uuid)    │◄──────┤ from_stop_id │
│ workday_id   │       │ to_stop_id   │
│ seq          │       │ workday_id   │
│ arrived_at   │       │ miles        │
│ left_at      │       │ method       │
│ lat, lng     │       └──────────────┘
│ accuracy_m   │
│ address      │
│ source       │
└──────────────┘
```

### Phase 2: Multi-Tenant Embed Mode

```
┌──────────────────┐
│  organizations   │
├──────────────────┤
│ id (uuid)        │
│ name             │
│ dwell_minutes    │ ← 5-30 min (default 10)
│ max_save_speed_mph │ ← 5-45 mph (default 25)
│ apply_speed_filter_to_drove_via │
└───────┬──────────┘
        │ 1:N
        ├──────────────────┬─────────────────────┐
        ▼                  ▼                     ▼
┌──────────────┐   ┌──────────────┐   ┌─────────────────┐
│ org_api_keys │   │external_users│   │org_allowed_origins│
├──────────────┤   ├──────────────┤   ├─────────────────┤
│ prefix       │   │ org_id       │   │ origin          │
│ key_hash     │   │ external_id  │   └─────────────────┘
│ kind (pk/sk) │   │ email        │
│ is_test      │   │ name         │
│ revoked_at   │   │ dwell_minutes│
└──────────────┘   │ max_save_speed_mph │
                   └───────┬──────┘
                           │ 1:N
                           ▼
┌───────────────────┐    ┌────────────────┐
│  saved_locations  │    │ passed_addresses│
├───────────────────┤    ├────────────────┤
│ external_user_id  │    │ saved_loc_id   │
│ lat, lng          │    │ address        │
│ address           │    │ lat, lng       │
│ source (manual/   │    │ recorded_at    │
│  auto_dwell/      │    └────────────────┘
│  stop_start)      │
│ saved_at          │
└───────────────────┘

┌───────────────────┐
│  position_points  │  ← Tracking data for dwell detection
├───────────────────┤
│ workday_id        │
│ lat, lng          │
│ recorded_at       │
│ client_point_id   │ ← Idempotent batch upload
│ device_speed_mps  │ ← Device-reported speed
│ speed_mps         │ ← Computed or device speed
│ speed_source      │ ← device | computed | unknown
│ is_slow           │ ← Below speed threshold?
└───────────────────┘
```

### Key Constraints

- One workday per user per calendar date (`uq_user_date`)
- Stops ordered by `seq` within a workday
- Legs link consecutive stops (from closed stop → new stop)
- Dwell minutes: 5-30 range, default 10 (`ck_org_dwell_range`, `ck_user_dwell_range`)
- Speed threshold: 5-45 mph range, default 25 (`ck_org_speed_range`, `ck_user_speed_range`)
- Saved location dedupe: 100m radius, 10 minute window

## API Endpoints

All endpoints prefixed with `/v1`.

### Auth (Phase 1 Standalone)

| Method | Path | Description |
|--------|------|-------------|
| POST | `/auth/signup` | Create account, return access token |
| POST | `/auth/login` | Authenticate, return access token |
| POST | `/auth/refresh` | Refresh access token using httpOnly cookie |
| POST | `/auth/logout` | Clear refresh cookie |
| GET | `/auth/me` | Get current user info |

### Stops

| Method | Path | Description |
|--------|------|-------------|
| POST | `/stops/start` | Start a new stop at coordinates |
| POST | `/stops/{id}/stop` | End the specified stop |

### Days

| Method | Path | Description |
|--------|------|-------------|
| GET | `/days/today` | Get today's workday with stops, legs, totals |

### Embed API (Phase 2 - requires X-Publishable-Key + Bearer token)

| Method | Path | Description |
|--------|------|-------------|
| POST | `/embed/sessions` | Token exchange (requires sk_* secret key) |
| POST | `/embed/stops/start` | Start tracking |
| POST | `/embed/stops/{id}/stop` | Stop tracking |
| GET | `/embed/days/today` | Get today's data |
| POST | `/embed/positions/batch` | Upload position points (idempotent) |
| POST | `/embed/locations/save` | Manual save location (speed-filtered) |
| GET | `/embed/days/today/locations` | Saved locations with drove-via |

### Organization Management (Phase 2 - requires org admin)

| Method | Path | Description |
|--------|------|-------------|
| POST | `/orgs` | Create organization |
| GET | `/orgs/{id}` | Get organization |
| PATCH | `/orgs/{id}` | Update organization settings |
| POST | `/orgs/{id}/api-keys` | Create API key (pk_* or sk_*) |
| GET | `/orgs/{id}/api-keys` | List API keys |
| DELETE | `/orgs/{id}/api-keys/{key_id}` | Revoke API key |
| POST | `/orgs/{id}/origins` | Add allowed origin |
| DELETE | `/orgs/{id}/origins/{origin_id}` | Remove allowed origin |
| POST | `/orgs/{id}/webhooks` | Create webhook endpoint |
| GET | `/orgs/{id}/webhooks` | List webhooks |

## Auth Flow

```
┌────────┐     ┌────────┐     ┌────────┐
│ Client │     │  API   │     │   DB   │
└───┬────┘     └───┬────┘     └───┬────┘
    │              │              │
    │ POST /login  │              │
    │──────────────►              │
    │              │ verify hash  │
    │              │──────────────►
    │              │              │
    │ access_token │              │
    │◄──────────────              │
    │ + Set-Cookie: refresh_token │
    │ (httpOnly, secure, sameSite=none)
    │              │              │
    │ GET /days/today             │
    │ Authorization: Bearer <access>
    │──────────────►              │
    │              │ decode JWT   │
    │              │ query user   │
    │              │──────────────►
    │              │              │
    │ workday data │              │
    │◄──────────────              │
```

- Access token: 15 min TTL, stored in localStorage
- Refresh token: 7 day TTL, httpOnly cookie
- Rate limiting: 5 failed logins per minute per email

## Speed Calculation (Phase 2)

Speed is calculated for each position point to filter saves while driving.

```
Position Point
      │
      ├─── Device speed available? ──Yes──► Use device speed (SpeedSource.device)
      │           │
      │           No
      │           │
      │           ▼
      │    Previous point available
      │    with good accuracy (<50m)?
      │           │
      │           ├──Yes──► Compute haversine speed (SpeedSource.computed)
      │           │
      │           No
      │           │
      │           ▼
      │    Unknown (SpeedSource.unknown)
      │
      ▼
Rolling Median Filter (3 samples)
      │
      ▼
Hysteresis State Machine
      │
      ├─── Currently slow + speed >= threshold ──► is_moving = true
      │
      └─── Currently moving + 2 consecutive slow ──► is_moving = false
```

### Speed Filter Rules

- **Default threshold**: 25 mph (11.18 m/s)
- **Configurable range**: 5-45 mph (per org and user override)
- **Manual save**: Blocked if `is_moving = true` (returns 422 `moving_too_fast`)
- **Auto-dwell detection**: Only considers slow points (`is_slow = true`)
- **Drove-via recording**: Configurable via `apply_speed_filter_to_drove_via` toggle
  - When enabled: fast points skip drove-via recording
  - When disabled (default): all geocoded points record drove-via

## Geocoding Flow

```
POST /stops/start { lat, lng, accuracy_m }
          │
          ▼
    ┌─────────────┐
    │ Mapbox token│──Yes──► Mapbox API
    │   set?      │              │
    └─────────────┘              │
          │ No                   │
          ▼                      ▼
    Nominatim API ◄──────────────┘
          │                      │
          │ (failure)            │ (success)
          ▼                      ▼
    "{lat},{lng}"          "123 Main St..."
```

## Dwell Detection (Phase 2)

Server-side auto-save of locations where the user stayed for DWELL_MINUTES.

```
Position Points (sorted by recorded_at)
      │
      ▼
Cluster Detection
      │
      ├─── Points within 100m radius (DWELL_RADIUS_M)
      │    with is_slow = true
      │
      ▼
Duration Check
      │
      ├─── Cluster spans >= DWELL_MINUTES (default 10, range 5-30)
      │
      ▼
Dedupe Check
      │
      ├─── No saved_location within 100m in last 10 minutes?
      │
      └─── Create SavedLocation(source="auto_dwell")
```

### Dwell Detection Rules

- **Cluster radius**: 100m (small jitter counts as same location)
- **Minimum duration**: 5-30 minutes (configurable per org/user, default 10)
- **Only slow points**: Fast points (`is_slow = false`) break a dwell cluster
- **Dedupe**: Won't create duplicate location within 100m + 10 minutes
- **Triggered on**: Position batch upload completes
- **Centroid**: Uses average lat/lng of cluster for saved location

## Routing/Mileage Flow

When starting a new stop (after the first):

```
Previous stop (closed) ──► New stop
        │                      │
        ├──────────────────────┤
        │    OSRM Request      │
        │  (driving distance)  │
        ▼                      │
    ┌─────────┐                │
    │ Success │──Yes──► miles, method="routing"
    └─────────┘
         │ No
         ▼
    haversine × 1.2 ──► miles, method="haversine"
```

## Frontend State

```
AuthContext
    │
    ├── user: User | null
    ├── loading: boolean
    └── login/signup/logout functions

TanStack Query
    │
    └── ["today"] ──► Workday | null
         │
         ├── Refetch every 30s
         └── Invalidated on start/stop mutations
```

## PWA Configuration

- **Manifest**: `manifest.webmanifest` with name, icons, theme color
- **Service Worker**: Workbox with `autoUpdate` strategy
- **Icons**: 192x192 and 512x512 PNG
- **Display**: Standalone, portrait orientation

## Embed Authentication (Phase 2)

```
Company Server                    SDK Client                     Mileage API
     │                                │                              │
     │ 1. POST /embed/sessions        │                              │
     │    X-Secret-Key: sk_live_*     │                              │
     │    { external_id, email, name }│                              │
     │────────────────────────────────────────────────────────────────►
     │                                │                              │
     │◄───────────────────────────────────────────────────────────────
     │    { embed_token, expires_at } │                              │
     │                                │                              │
     │ 2. Pass token to client        │                              │
     │────────────────────────────────►                              │
     │                                │                              │
     │                                │ 3. API calls                 │
     │                                │    Authorization: Bearer <token>
     │                                │    X-Publishable-Key: pk_live_*
     │                                │    Origin: https://app.co    │
     │                                │────────────────────────────────►
     │                                │                              │
     │                                │◄───────────────────────────────
     │                                │    (data)                    │
```

### Token Validation

1. **Bearer token**: JWT with `aud=embed`, 15 min TTL
2. **Publishable key**: Must match token's org
3. **Origin**: Must be in org's allowed origins list
4. **Scopes**: Token carries scopes like `track`, `save_location`

## Webhook Delivery (Phase 2)

Events are delivered to registered webhook endpoints with HMAC-SHA256 signatures.

```
Event Occurs
     │
     ▼
Queue Webhook Delivery
     │
     ├─── For each active webhook endpoint
     │
     ▼
Build Payload
     │
     ├─── { event, data, timestamp }
     │
     ▼
Sign with HMAC-SHA256
     │
     ├─── X-Signature: sha256=<hex>
     │    Signature = HMAC(timestamp + "." + payload, secret)
     │
     ▼
Deliver with Retry
     │
     ├─── Timeout: 30s
     └─── Retries: 3 with exponential backoff
```

### Webhook Events

| Event | Description |
|-------|-------------|
| `location.saved` | New saved location (manual or auto-dwell) |
| `tracking.started` | Workday/tracking started |
| `tracking.ended` | Workday/tracking ended |
