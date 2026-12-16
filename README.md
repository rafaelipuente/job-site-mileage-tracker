# Job Site Mileage Tracker

A mobile-first PWA for construction and flagging workers to log job-site stops and mileage between them.

## Overview

This app allows workers to:
- Tap to start/stop when arriving at and leaving job sites
- Automatically track mileage driven between stops
- View a timeline of today's activity with total hours and miles

## Tech Stack

- **Backend**: Python 3.12, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL
- **Frontend**: React 19, TypeScript, Vite, Tailwind CSS v4, PWA (installable)
- **iOS**: Capacitor 8, Swift Package Manager
- **Auth**: Argon2 password hashing, JWT access tokens, httpOnly refresh cookies, Sign in with Apple

## Local Development

### Prerequisites

- Node.js 20+ (avoid Node 26+ which crashes the backend with SlowBuffer issues)
- Python 3.12+
- PostgreSQL 14+

### Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # or `venv\Scripts\activate` on Windows

# Install dependencies
pip install -e ".[dev]"

# Copy and configure environment
cp .env.example .env
# Edit .env with your DATABASE_URL and JWT_SECRET_KEY

# Run migrations
alembic upgrade head

# Start the server
uvicorn app.main:app --reload --host 0.0.0.0 --port 5555
```

### Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Copy and configure environment
cp .env.example .env
# Edit .env if your API is not at localhost:5555

# Start dev server
npm run dev
```

The frontend runs at http://localhost:3333, API at http://localhost:5555.

### Running Tests

```bash
# Backend tests (requires PostgreSQL)
cd backend
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/mileage_tracker_test \
JWT_SECRET_KEY=test-secret \
pytest tests/ -v

# Frontend tests
cd frontend
npm test
```

## Environment Variables

### Backend (`backend/.env`)

| Variable | Description | Required |
|----------|-------------|----------|
| `DATABASE_URL` | PostgreSQL connection string | Yes |
| `JWT_SECRET_KEY` | Secret for signing JWT tokens | Yes |
| `CORS_ORIGINS` | Comma-separated allowed origins | Yes |
| `GEOCODER_USER_AGENT` | User-Agent for Nominatim requests | Yes |
| `MAPBOX_TOKEN` | Optional Mapbox API token for better geocoding | No |

### Frontend (`frontend/.env`)

| Variable | Description | Required |
|----------|-------------|----------|
| `VITE_API_URL` | Backend API URL (default: http://localhost:5555) | No |

## Deployment

### Backend on Render

The included `render.yaml` sets up:
- A web service for the API
- A free PostgreSQL database

1. Connect your repo to Render
2. Create a Blueprint deployment
3. Set `CORS_ORIGINS` to your frontend URL
4. Run migrations: `alembic upgrade head`

### Frontend on Vercel

1. Import the repo to Vercel
2. Set root directory to `frontend`
3. Set environment variable `VITE_API_URL` to your Render API URL
4. Deploy

## iOS Native App

The project includes a Capacitor-based iOS app with:
- **Real background location tracking** via `@capacitor-community/background-geolocation`
- **Secure token storage** in iOS Keychain via `capacitor-secure-storage-plugin`
- **Sign in with Apple** authentication
- **Account deletion** for App Store compliance (5.1.1(v))

See [`docs/IOS.md`](docs/IOS.md) for setup and deployment instructions.

### Run on your iPhone

The iPhone app is the Capacitor project in `frontend/ios`. It is signed with the Apple Development identity for rafaelipuente@gmail.com, team `DKTN5YLKR4`. If that team is a free personal Apple ID, the installed app expires after about 7 days and must be rebuilt and reinstalled.

The public API is not live yet. A free Render Postgres database named `mileage-tracker-db` exists in the Oregon workspace, and `render.yaml` describes the free web service. Render could not clone the private GitHub repo because Git deployment credentials are not connected. Connect GitHub at https://dashboard.render.com/u/settings#account-security and grant this repository, then apply the Blueprint. After the service is healthy, its HTTPS URL is the API base.

Build the phone app only after that URL exists. Do not use `frontend/.env.local` for this build (that file turns on dev auto-login):

```bash
cd frontend
mv .env.local /tmp/mileage-env-local.bak  # if the file exists
VITE_API_URL=https://YOUR-API.onrender.com \
CAPACITOR_API_URL=https://YOUR-API.onrender.com \
npm run build
npx cap sync ios
mv /tmp/mileage-env-local.bak .env.local  # restore local testing
```

Then, with the iPhone unlocked and plugged in:

```bash
cd ios/App
xcodebuild -project App.xcodeproj -scheme App -configuration Debug \
  -destination 'id=00008140-000E1104260B001C' \
  -allowProvisioningUpdates \
  DEVELOPMENT_TEAM=DKTN5YLKR4 CODE_SIGN_STYLE=Automatic \
  -derivedDataPath build
xcrun devicectl device install app --device 00008140-000E1104260B001C \
  build/Build/Products/Debug-iphoneos/App.app
xcrun devicectl device process launch --device 00008140-000E1104260B001C \
  com.mileagetracker.app
```

He signs up for a real account on the phone. The dev auto-login must stay out of this build.

Render's free web service sleeps after about 15 minutes without traffic. The first open after that can take up to a minute while it wakes. Start and stop taps are stored on the phone and uploaded when the API answers, including the time they were tapped.

### Quick Start (Simulator)

```bash
cd frontend
npm install
npm run cap:ios  # Builds web, syncs to Capacitor, opens Xcode
# Select a simulator in Xcode and click Run
```

## Known Limitations

- **Web PWA**: Geolocation only works while the app is foregrounded. Use the iOS native app for background location permission. Mileage is still the road distance between Start taps, not a GPS breadcrumb recorded in a pocket.
- **Offline taps**: Start and Stop are saved on the phone if the API cannot be reached, then uploaded with the original times. A drive that was never tapped is not stored.
- **Geocoding rate limits**: Nominatim has a 1 request/second limit. High-volume usage should use Mapbox.
- **OSRM availability**: The public OSRM server may be slow or unavailable; falls back to haversine estimate.

## Project Structure

```
/
├── backend/
│   ├── app/
│   │   ├── routers/     # API endpoints
│   │   ├── services/    # Geocoding, routing
│   │   └── models.py    # SQLAlchemy models
│   ├── alembic/         # Database migrations
│   └── tests/           # pytest tests
├── frontend/
│   ├── src/
│   │   ├── api/         # API client
│   │   ├── components/  # React components
│   │   ├── pages/       # Route pages
│   │   └── contexts/    # Auth context
│   └── public/          # PWA assets
├── docs/
│   ├── ARCHITECTURE.md
│   ├── PHASES.md
│   └── DECISIONS.md
├── render.yaml          # Render deployment config
└── CHANGELOG.md
```

## License

Private/proprietary.
