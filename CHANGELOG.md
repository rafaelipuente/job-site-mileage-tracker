# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [0.1.0] - 2024-XX-XX

### Added

#### Backend
- FastAPI application with `/v1` API prefix
- User authentication with Argon2 password hashing
- JWT access tokens (15 min TTL) and httpOnly refresh cookies (7 day TTL)
- Rate-limited login (5 attempts per minute per email)
- PostgreSQL database with SQLAlchemy 2.0 ORM
- Alembic migrations for database schema
- Data models: users, workdays, stops, legs
- API endpoints:
  - `POST /v1/auth/signup` - Create account
  - `POST /v1/auth/login` - Authenticate
  - `POST /v1/auth/refresh` - Refresh tokens
  - `POST /v1/auth/logout` - Clear session
  - `GET /v1/auth/me` - Current user info
  - `POST /v1/stops/start` - Start a new stop
  - `POST /v1/stops/{id}/stop` - End a stop
  - `GET /v1/days/today` - Get today's activity
- Server-side reverse geocoding (Nominatim + Mapbox fallback)
- Driving distance calculation (OSRM + haversine fallback)
- Health check endpoint at `/health`
- 35 pytest tests covering auth, stops, days, routing

#### Frontend
- React 18 + TypeScript + Vite
- Tailwind CSS v4 for styling
- PWA manifest and service worker (installable on iOS/Android)
- Login and signup pages
- Home page with large Start/Stop button
  - Press feedback with scale animation
  - Haptic feedback via `navigator.vibrate`
  - Pulse ring animation while stop is active
  - Live elapsed timer
  - Current address display
  - Daily totals when idle
- Today page with vertical timeline
  - Stop cards with address, times, duration
  - Leg rows with mileage
  - Totals header
- Bottom tab navigation (Home, Today)
- TanStack Query for data fetching with 30s auto-refresh
- Auth context with token refresh
- Geolocation hook with error handling
- Mobile-first dark UI
- 8 Vitest component tests for StartStopButton

#### Infrastructure
- `render.yaml` for Render deployment (API + free Postgres)
- Frontend deployable to Vercel
- Environment variable configuration via `.env` files

#### Documentation
- README with setup instructions
- `docs/ARCHITECTURE.md` - Technical architecture
- `docs/PHASES.md` - Development roadmap
- `docs/DECISIONS.md` - Decision log
- `CHANGELOG.md` - This file

### Security
- Passwords hashed with Argon2
- JWT tokens with configurable expiry
- httpOnly cookies for refresh tokens
- CORS configuration
- Input validation on all endpoints

### Known Limitations
- iOS Safari/PWA: Geolocation only works while foregrounded
- No offline support (Phase 4)
- No history view (Phase 3)
- No map visualization (Phase 2)

## [0.2.0] - 2024-XX-XX (Phase 2: Embeddable SDK)

### Added

#### Multi-Tenant Backend
- Organization model with configurable settings
  - `dwell_minutes`: 5-30 min (default 10) for auto-dwell detection
  - `max_save_speed_mph`: 5-45 mph (default 25) for speed filtering
  - `apply_speed_filter_to_drove_via`: toggle for drove-via filtering
- API key management (Stripe-style prefixes)
  - `pk_live_*` / `pk_test_*` - Publishable keys for client SDKs
  - `sk_live_*` / `sk_test_*` - Secret keys for server-to-server
  - Key hashing with pepper for secure storage
  - Revocation support
- External users (org's end users)
  - User-level setting overrides for dwell and speed
- Allowed origins for CORS per organization
- Webhook system with HMAC-SHA256 signatures

#### Embed Authentication
- Token exchange endpoint: `POST /v1/embed/sessions`
- 15-minute embed tokens with `aud=embed`
- Scope-based authorization (`track`, `save_location`)
- Publishable key + Bearer token + Origin validation

#### Saved Locations
- Manual save with speed filter (422 if moving)
- Auto-dwell detection server-side
- Dedupe: 100m radius, 10-minute window
- Sources: `manual`, `auto_dwell`, `stop_start`
- Passed addresses ("drove via") as secondary detail

#### Speed Calculation
- Device speed preferred over computed
- Computed fallback from GPS fixes (Haversine)
- Rolling median filter (3 samples) for noise
- Hysteresis: 2 consecutive slow samples to exit "moving"
- Speed source tracking: `device`, `computed`, `unknown`

#### Position Batching
- Idempotent upload with `client_point_id`
- Handles late/out-of-order data via `recorded_at`
- Triggers dwell detection on batch completion

#### Embed API Routes
- `POST /v1/embed/stops/start` - Start tracking
- `POST /v1/embed/stops/{id}/stop` - Stop tracking
- `GET /v1/embed/days/today` - Today's workday
- `POST /v1/embed/positions/batch` - Upload positions
- `POST /v1/embed/locations/save` - Manual save
- `GET /v1/embed/days/today/locations` - Saved locations with drove-via

#### Database
- New tables: `organizations`, `org_api_keys`, `external_users`,
  `org_allowed_origins`, `org_webhooks`, `saved_locations`,
  `passed_addresses`, `position_points`
- Check constraints for dwell (5-30) and speed (5-45) ranges
- Migration: `002_phase2_multi_tenant.py`

#### Tests
- `test_api_keys.py`: Key generation, hashing, parsing
- `test_speed.py`: Speed calculation, hysteresis, thresholds
- `test_dwell.py`: Cluster detection, dedupe
- `test_embed.py`: Token creation, expiry, scopes
- `test_drove_via.py`: Speed filter toggle, dedupe

#### Documentation
- `docs/INTEGRATION.md` - SDK integration guide
- Updated `docs/ARCHITECTURE.md` with Phase 2 diagrams
- Updated `docs/DECISIONS.md` with Phase 2 rationale

### Changed
- Users table now has optional `org_id` and role
- Workdays support both `user_id` (standalone) and `external_user_id` (embed)

### Security
- API key pepper in environment
- Secret keys never exposed to browsers
- Origin validation on embed requests
- Webhook signature verification
