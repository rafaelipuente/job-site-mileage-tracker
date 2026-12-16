# SDK Integration Guide

This guide covers integrating the mileage tracker into your application using the embed SDK.

## Overview

The mileage tracker can be embedded in three ways:

1. **React Components** (`@mileage-tracker/react`) - Full React integration
2. **Core SDK** (`@mileage-tracker/core`) - Framework-agnostic TypeScript
3. **Web Component** (`<mileage-tracker>`) - Drop-in HTML element

## Authentication Flow

Embed authentication uses a two-step token exchange:

```
┌──────────────────┐      ┌──────────────────┐      ┌──────────────────┐
│   Your Server    │      │   Your Client    │      │  Mileage API     │
└────────┬─────────┘      └────────┬─────────┘      └────────┬─────────┘
         │                         │                         │
         │  1. POST /v1/embed/sessions                      │
         │    X-Secret-Key: sk_live_*                       │
         │    { external_id, email, name }                  │
         │──────────────────────────────────────────────────►
         │                         │                         │
         │◄──────────────────────────────────────────────────
         │    { embed_token, expires_at }                   │
         │                         │                         │
         │  2. Return token to client                       │
         │────────────────────────►                         │
         │                         │                         │
         │                         │  3. SDK API calls      │
         │                         │    Authorization: Bearer <token>
         │                         │    X-Publishable-Key: pk_live_*
         │                         │──────────────────────────►
```

**Important**: Secret keys (`sk_*`) must NEVER be exposed to browsers or mobile apps.

## Server-Side Setup

### Token Exchange Endpoint

Create an endpoint on your server that exchanges user identity for an embed token:

```typescript
// Node.js / Express example
app.post('/api/mileage-token', async (req, res) => {
  const response = await fetch('https://api.mileagetracker.com/v1/embed/sessions', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Secret-Key': process.env.MILEAGE_SECRET_KEY, // sk_live_*
    },
    body: JSON.stringify({
      external_id: req.user.id,  // Your user's ID
      email: req.user.email,     // Optional
      name: req.user.name,       // Optional
    }),
  });

  const { embed_token, expires_at } = await response.json();
  res.json({ token: embed_token, expiresAt: expires_at });
});
```

## Client-Side Integration

### React Components

```bash
npm install @mileage-tracker/react
```

```tsx
import { MileageTrackerProvider, SaveLocationButton, AddressTrail } from '@mileage-tracker/react';

function App() {
  const getToken = async () => {
    const res = await fetch('/api/mileage-token', { credentials: 'include' });
    const { token } = await res.json();
    return token;
  };

  return (
    <MileageTrackerProvider
      publishableKey="pk_live_..."
      getToken={getToken}
      onTokenExpired={getToken}
    >
      <SaveLocationButton />
      <AddressTrail />
    </MileageTrackerProvider>
  );
}
```

### Core SDK (Framework-Agnostic)

```bash
npm install @mileage-tracker/core
```

```typescript
import { MileageTracker, BrowserPositionProvider } from '@mileage-tracker/core';

const tracker = new MileageTracker({
  publishableKey: 'pk_live_...',
  getToken: async () => {
    const res = await fetch('/api/mileage-token');
    return (await res.json()).token;
  },
  positionProvider: new BrowserPositionProvider(),
});

// Start tracking
await tracker.startTracking();

// Save current location
const location = await tracker.saveLocation();

// Stop tracking
await tracker.stopTracking();
```

### Web Component

```html
<script src="https://cdn.mileagetracker.com/embed.js"></script>

<mileage-tracker
  publishable-key="pk_live_..."
  token-endpoint="/api/mileage-token"
></mileage-tracker>
```

## PositionProvider Interface

The SDK abstracts location access behind a `PositionProvider` interface:

```typescript
interface PositionProvider {
  start(
    onPosition: (position: Position) => void,
    onError: (error: PositionError) => void
  ): void;

  stop(): void;

  permissionStatus(): Promise<'granted' | 'denied' | 'prompt'>;
}

interface Position {
  lat: number;
  lng: number;
  accuracy_m: number;
  speed_mps?: number;  // Device-reported speed
  recorded_at: Date;
}
```

### Built-in Providers

- **BrowserPositionProvider**: Uses `navigator.geolocation`
- **MockPositionProvider**: For testing

### Custom Providers

Implement for Capacitor, Cordova, or native SDKs:

```typescript
import { PositionProvider, Position } from '@mileage-tracker/core';
import { Geolocation } from '@capacitor/geolocation';

class CapacitorPositionProvider implements PositionProvider {
  private watchId: string | null = null;

  start(onPosition: (p: Position) => void, onError: (e: Error) => void): void {
    Geolocation.watchPosition(
      { enableHighAccuracy: true },
      (pos, err) => {
        if (err) {
          onError(err);
        } else if (pos) {
          onPosition({
            lat: pos.coords.latitude,
            lng: pos.coords.longitude,
            accuracy_m: pos.coords.accuracy,
            speed_mps: pos.coords.speed ?? undefined,
            recorded_at: new Date(pos.timestamp),
          });
        }
      }
    ).then(id => { this.watchId = id; });
  }

  stop(): void {
    if (this.watchId) {
      Geolocation.clearWatch({ id: this.watchId });
      this.watchId = null;
    }
  }

  async permissionStatus(): Promise<'granted' | 'denied' | 'prompt'> {
    const status = await Geolocation.checkPermissions();
    return status.location as 'granted' | 'denied' | 'prompt';
  }
}
```

## Speed Filtering

Locations cannot be saved while moving at car speed.

### Default Behavior

- Threshold: 25 mph (configurable 5-45 mph per org)
- Manual saves blocked while moving (422 `moving_too_fast` error)
- Auto-dwell detection only considers slow points

### Handling Speed Blocks

```typescript
try {
  await tracker.saveLocation();
} catch (error) {
  if (error.code === 'moving_too_fast') {
    showToast('Please stop moving before saving a location');
  }
}
```

### React Component

```tsx
<SaveLocationButton
  onSpeedBlock={() => showToast('Please stop moving')}
/>
```

## Dwell Detection

Locations are automatically saved when the user stays in one place.

### Configuration

| Setting | Range | Default | Description |
|---------|-------|---------|-------------|
| `dwell_minutes` | 5-30 | 10 | Minutes before auto-save |
| `max_save_speed_mph` | 5-45 | 25 | Speed threshold |

Set via organization settings or per-user override.

### How It Works

1. Position points uploaded via `POST /v1/embed/positions/batch`
2. Server clusters points within 100m radius
3. If cluster has slow points spanning `dwell_minutes`, auto-save
4. Dedupe: no duplicate within 100m and 10 minutes

## Webhooks

Receive real-time notifications for location events.

### Setup

Register webhook endpoints in your organization settings:

```bash
POST /v1/orgs/{org_id}/webhooks
{
  "url": "https://your-app.com/webhooks/mileage",
  "events": ["location.saved", "tracking.started", "tracking.ended"]
}
```

### Payload Format

```json
{
  "event": "location.saved",
  "timestamp": "2024-01-15T10:30:00Z",
  "data": {
    "location_id": "uuid",
    "external_user_id": "your-user-id",
    "lat": 40.7128,
    "lng": -74.006,
    "address": "123 Main St, City, ST",
    "source": "auto_dwell"
  }
}
```

### Signature Verification

Verify the `X-Signature` header:

```typescript
import crypto from 'crypto';

function verifyWebhook(payload: string, signature: string, secret: string): boolean {
  const [timestamp, hash] = signature.split(',');
  const expected = crypto
    .createHmac('sha256', secret)
    .update(`${timestamp}.${payload}`)
    .digest('hex');
  
  return hash === `sha256=${expected}`;
}
```

### Events

| Event | Description |
|-------|-------------|
| `location.saved` | Manual or auto-dwell location saved |
| `tracking.started` | User started tracking |
| `tracking.ended` | User stopped tracking |

## CORS Configuration

Add your app's origin to the organization's allowed origins:

```bash
POST /v1/orgs/{org_id}/origins
{
  "origin": "https://your-app.com"
}
```

Multiple origins supported (e.g., staging and production).

## Error Codes

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `invalid_token` | 401 | Token expired or invalid |
| `origin_not_allowed` | 403 | Origin not in allowed list |
| `moving_too_fast` | 422 | Cannot save while moving |
| `duplicate_location` | 409 | Location already saved nearby |
| `scope_required` | 403 | Token missing required scope |

## Best Practices

1. **Token Refresh**: Tokens expire in 15 minutes. Use `onTokenExpired` callback.
2. **Error Handling**: Always handle `moving_too_fast` gracefully.
3. **Offline Support**: SDK queues positions when offline, uploads when connected.
4. **Battery**: Use appropriate position update interval (default 5s).
5. **Privacy**: Only track when user explicitly starts tracking.
