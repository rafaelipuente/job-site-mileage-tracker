# Technical Decisions Log

## 2024-01-XX: Initial Architecture

### Decision: FastAPI over Django/Flask

**Context**: Need a Python backend for API-only service with async support.

**Options**:
1. Django REST Framework - full-featured but heavy
2. Flask - simple but lacks async natively
3. FastAPI - modern async, auto-docs, Pydantic validation

**Decision**: FastAPI

**Rationale**:
- Native async for non-blocking geocoding/routing calls
- Automatic OpenAPI docs
- Pydantic v2 for request/response validation
- Modern Python typing support

---

### Decision: Argon2 over bcrypt for password hashing

**Context**: Need secure password hashing.

**Options**:
1. bcrypt - battle-tested, widely used
2. Argon2 - newer, winner of Password Hashing Competition

**Decision**: Argon2

**Rationale**:
- Memory-hard (resistant to GPU attacks)
- Recommended by OWASP
- `argon2-cffi` library is well-maintained

---

### Decision: httpOnly refresh tokens over localStorage

**Context**: How to handle token refresh securely.

**Options**:
1. Both tokens in localStorage - simpler but XSS vulnerable
2. Refresh in httpOnly cookie - requires CORS but more secure

**Decision**: httpOnly cookie for refresh token

**Rationale**:
- Refresh tokens are long-lived (7 days)
- httpOnly prevents JavaScript access
- SameSite=None allows cross-origin while still being secure
- Access token in localStorage is acceptable (short-lived, 15 min)

---

### Decision: Server-side geocoding

**Context**: Need to convert coordinates to addresses.

**Options**:
1. Client-side geocoding - requires API key exposure
2. Server-side geocoding - keeps keys secret, consistent results

**Decision**: Server-side

**Rationale**:
- API keys stay on server
- Can implement rate limiting
- Consistent geocoding across all clients
- Fallback chain: Mapbox → Nominatim → raw coordinates

---

### Decision: OSRM with haversine fallback for routing

**Context**: Need driving distances between stops.

**Options**:
1. Google Maps API - expensive, requires billing
2. Mapbox Directions - good but paid
3. OSRM - free, open source
4. Haversine formula - free but straight-line

**Decision**: OSRM primary, haversine×1.2 fallback

**Rationale**:
- OSRM is free and reasonably accurate
- Public OSRM server available for moderate use
- Haversine×1.2 provides reasonable estimate when OSRM fails
- `method` field tracks which was used for transparency

---

### Decision: Vite over Create React App

**Context**: Need React build tooling.

**Options**:
1. Create React App - deprecated, slow
2. Vite - fast, modern, good ecosystem

**Decision**: Vite

**Rationale**:
- CRA is effectively abandoned
- Vite has 10x faster HMR
- Native ESM support
- Better plugin ecosystem (PWA plugin)

---

### Decision: TanStack Query over Redux/Zustand

**Context**: Need state management for server data.

**Options**:
1. Redux Toolkit - powerful but verbose
2. Zustand - simple but manual cache management
3. TanStack Query - designed for server state

**Decision**: TanStack Query

**Rationale**:
- Automatic caching and refetching
- Background updates every 30s built-in
- Mutation invalidation is declarative
- No boilerplate for common patterns

---

### Decision: One workday per user per date

**Context**: How to group stops.

**Options**:
1. Explicit "start day" / "end day" buttons
2. Automatic grouping by calendar date
3. Configurable day boundaries

**Decision**: Automatic by calendar date (user's local time)

**Rationale**:
- Simplest UX - no extra buttons
- Matches how workers think about "today"
- Database constraint prevents duplicates
- Can revisit if night-shift workers need different behavior

---

### Decision: Tailwind v4 over v3

**Context**: CSS framework version.

**Options**:
1. Tailwind v3 - stable, well-documented
2. Tailwind v4 - newer, native CSS imports

**Decision**: Tailwind v4

**Rationale**:
- Simpler setup (no PostCSS config needed)
- Native `@import "tailwindcss"` syntax
- Better Vite integration
- Still compatible with all v3 utilities

---

## Tradeoffs Accepted

### No SSR/SSG

- PWA doesn't need SEO
- Simpler deployment (static files)
- Faster development iteration

### No database connection pooling

- Using SQLAlchemy's built-in pooling
- Good enough for moderate traffic
- Can add PgBouncer later if needed

### No WebSocket for real-time updates

- Polling every 30s is sufficient for Phase 1
- Simpler infrastructure
- Can add later for multi-device sync

### No email verification

- Reduces friction for Phase 1 testing
- Can add before "employer accounts" feature

---

## 2024-XX-XX: Phase 2 Decisions

### Decision: Stripe-style API key prefixes

**Context**: Need identifiable API keys for SDK authentication.

**Options**:
1. Random opaque strings
2. JWT-based API keys
3. Prefixed keys (pk_live_*, sk_live_*, pk_test_*, sk_test_*)

**Decision**: Stripe-style prefixes

**Rationale**:
- Immediately identifiable key type from prefix
- Live vs test mode visible in key
- Industry standard (Stripe, Twilio, etc.)
- `last4` field for display without exposing full key

---

### Decision: Device speed preferred over computed

**Context**: How to determine user's speed for filtering saves.

**Options**:
1. Always compute from GPS fixes
2. Always use device speed
3. Prefer device speed, fallback to computed

**Decision**: Device speed preferred with computed fallback

**Rationale**:
- Device speed comes from GPS chipset with Doppler
- More accurate than computing from two fixes
- Computed speed requires good accuracy (<50m) and time delta (>3s)
- Fallback ensures we always have a speed estimate when possible

---

### Decision: Rolling median for speed smoothing

**Context**: GPS speed can be noisy with sudden spikes.

**Options**:
1. Simple moving average - susceptible to outliers
2. Exponential smoothing - complex to tune
3. Rolling median - robust to outliers

**Decision**: Rolling median of 3 samples

**Rationale**:
- Median ignores single-sample spikes
- Window of 3 balances responsiveness and smoothing
- Simple to implement and reason about
- Example: [5, 5, 50] m/s → median 5, spike filtered

---

### Decision: Hysteresis for slow/moving transitions

**Context**: Prevent rapid flickering between states at threshold.

**Options**:
1. Simple threshold crossing
2. Hysteresis with different up/down thresholds
3. Consecutive sample requirement

**Decision**: Require 2 consecutive slow samples to exit "moving" state

**Rationale**:
- Prevents single brief pause from triggering "slow"
- Moving → slow requires sustained low speed
- Slow → moving is immediate (single fast sample)
- Asymmetric because false "moving" is less harmful than false "slow"

---

### Decision: Server-side dwell detection

**Context**: Auto-save locations after user stays for N minutes.

**Options**:
1. Client-side dwell detection
2. Server-side dwell detection
3. Hybrid approach

**Decision**: Server-side only

**Rationale**:
- Works with any PositionProvider (browser, Capacitor, native)
- Client can be offline/backgrounded
- Server has complete view of all position data
- Consistent behavior across all clients and SDKs
- Position batching supports late/out-of-order data

---

### Decision: Idempotent position batching with client_point_id

**Context**: Client may retry failed uploads or send overlapping batches.

**Options**:
1. Accept duplicates (client de-dupes)
2. Reject if any duplicate found
3. Upsert on client-generated ID

**Decision**: Idempotent upsert using client_point_id

**Rationale**:
- Client assigns UUID to each point before upload
- Server uses INSERT ... ON CONFLICT DO NOTHING
- Safe to retry failed batches
- Handles background tracking with late uploads
- recorded_at timestamp handles out-of-order delivery

---

### Decision: 25 mph default speed threshold

**Context**: At what speed should location saves be blocked?

**Options**:
1. 15 mph (school zone speed)
2. 25 mph (residential street speed)
3. 35 mph (urban arterial)
4. 45 mph (highway)

**Decision**: 25 mph default, configurable 5-45 mph

**Rationale**:
- 25 mph catches most driving (even slow neighborhood streets)
- Workers stopping at sites unlikely to be moving >25 mph
- Walking/biking typically <15 mph
- Config range allows adjustment for different use cases
- Per-org and per-user overrides for flexibility

---

### Decision: Drove-via filter toggle per org/user

**Context**: Should speed filter apply to passed_addresses?

**Options**:
1. Always filter drove-via by speed
2. Never filter drove-via
3. Configurable toggle

**Decision**: Configurable, default false (record all)

**Rationale**:
- Some orgs want complete address trail
- Others want only significant stops
- Default captures all addresses (more data, can filter later)
- Toggle provides flexibility without breaking existing behavior

---

### Decision: 15-minute embed token TTL

**Context**: How long should SDK embed tokens be valid?

**Options**:
1. Short (5 min) - most secure, frequent refresh
2. Medium (15 min) - balance of security and UX
3. Long (1 hour) - less refresh, higher risk

**Decision**: 15 minutes

**Rationale**:
- Matches access token TTL from Phase 1
- Company server must call token exchange periodically
- Short enough to limit exposure if leaked
- Long enough that refresh overhead is minimal
- Consistent with Phase 1 auth model

---

### Decision: HMAC-SHA256 webhook signatures

**Context**: How to verify webhook authenticity.

**Options**:
1. Shared secret in header (vulnerable to replay)
2. RSA signatures (complex key management)
3. HMAC-SHA256 with timestamp

**Decision**: HMAC-SHA256 with timestamp prefix

**Rationale**:
- Industry standard (Stripe, GitHub)
- Timestamp prevents replay attacks
- Symmetric key simpler than RSA
- Signature format: `sha256=HMAC(timestamp.payload, secret)`
- Receiver validates timestamp within tolerance (5 min)
