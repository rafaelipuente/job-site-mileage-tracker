# Job Site Mileage Tracker

I built this to track mileage between job sites for my traffic-control work. I tap Start when I arrive and Stop when I leave. The phone keeps those taps if I have no signal, and the server turns the stops into hours on site and miles driven.

The API is live at https://mileage-tracker-api-5yan.onrender.com.

## What it does

- Sign up, log in, or use Sign in with Apple
- Record a job-site stop from the phone's location
- Close the stop when I leave, keeping the time I actually tapped
- Calculate the driving distance from the previous stop
- Show today's stops, hours, and miles
- Save an extra location pin while I am on site

## Stack

- React and TypeScript, built with Vite
- Capacitor iOS app, with background location permission and the iOS Keychain
- FastAPI
- PostgreSQL

## Architecture

The iPhone app is the React UI inside a Capacitor shell. It talks to the FastAPI API over HTTPS. The API stores users, workdays, stops, and the legs between stops in Postgres.

Tapping Start sends one GPS fix. The API reverse-geocodes it, opens a stop, and if I already closed an earlier stop today it asks a routing service for the driving miles (and falls back to a straight-line estimate). Tapping Stop sets the leave time. Miles are the road distance between those stops, not a breadcrumb trail recorded while the phone is in a pocket.

```
iPhone app  -->  FastAPI  -->  Postgres
                  |    \
                  |     routing / geocoding
                  |
             JWT + refresh cookie
```

## Offline queue

If the API is asleep or the phone has no signal, Start and Stop are written to storage on the device and sent later, in order, with the original times. A drive I never tap is not stored. When the free server has been idle it can take a minute to wake up; the queue waits for that.

## Security

Real accounts only. Passwords are hashed with Argon2. The API issues a short-lived JWT and an httpOnly refresh cookie. On the iPhone, the access token is stored in the Keychain. Sign in with Apple is supported. Production secrets live in the host's environment variables, not in this repository. The local dev auto-login file is gitignored and is not part of the phone build.

## Screenshots

Captured at iPhone size from the real UI.

| Sign in | Start |
| --- | --- |
| ![Sign in](docs/screenshots/screenshot-login.png) | ![Start](docs/screenshots/screenshot-home-idle.png) |

| On site | Today |
| --- | --- |
| ![On site](docs/screenshots/screenshot-home-active.png) | ![Today](docs/screenshots/screenshot-today.png) |

## How to run

### API

```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
# set DATABASE_URL and JWT_SECRET_KEY
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 5555
```

### Web app

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

The site is at http://localhost:3333 and expects the API at http://localhost:5555.

### iPhone

Plug in the phone, unlock it, and trust this Mac. Xcode has to be signed in to the Apple ID for personal team `5264FZA3B7` (Xcode → Settings → Accounts), or it cannot create a provisioning profile. The bundle id is `com.rafaelipuente.mileagetracker`. After install, trust the developer in Settings → General → VPN & Device Management. Build against the hosted API without the local auto-login file:

```bash
cd frontend
mv .env.local /tmp/mileage-env-local.bak   # if that file exists
VITE_API_URL=https://mileage-tracker-api-5yan.onrender.com \
CAPACITOR_API_URL=https://mileage-tracker-api-5yan.onrender.com \
npm run build
mv /tmp/mileage-env-local.bak .env.local   # restore local testing
npx cap sync ios
cd ios/App
xcodebuild -project App.xcodeproj -scheme App -configuration Debug \
  -destination 'id=YOUR-IPHONE-UDID' \
  -allowProvisioningUpdates \
  DEVELOPMENT_TEAM=5264FZA3B7 CODE_SIGN_STYLE=Automatic \
  -derivedDataPath build build
```

Then install and launch the `.app` under `build/Build/Products/Debug-iphoneos/` with `xcrun devicectl`. On a free personal Apple ID the install expires in about 7 days, so rebuild and reinstall. The hosted API is on Render's free tier and sleeps after about 15 minutes of no traffic.

Location permission strings and background location mode are already in `Info.plist`. More detail is in [docs/IOS.md](docs/IOS.md).

## Tests

```bash
cd backend && pytest tests/
cd frontend && npm test
```

The last full run here was 151 backend tests and 14 frontend tests.
