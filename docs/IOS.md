# iOS Development Guide

This guide covers building and running the iOS app locally on a Mac, and preparing for App Store submission via TestFlight.

## Prerequisites

- macOS with Xcode 15+ installed
- Node.js 20+
- iOS Simulator or physical device

## Quick Start (Simulator)

1. **Install dependencies:**
   ```bash
   cd frontend
   npm install
   ```

2. **Build and open in Xcode:**
   ```bash
   npm run cap:ios
   ```
   This builds the web app, syncs to Capacitor, and opens Xcode.

3. **Select a simulator** in Xcode's device dropdown (e.g., "iPhone 15 Pro")

4. **Click Run** (▶) or press `Cmd+R`

5. **Start the backend** (in another terminal):
   ```bash
   cd backend
   pip install -r requirements.txt
   uvicorn app.main:app --reload --port 5555
   ```

The app connects to `http://localhost:5555` by default for API calls.

## Configuring the API URL

The API URL is set via the `VITE_API_URL` environment variable during the web build:

```bash
# Point to a different backend
VITE_API_URL=https://api.example.com npm run build
npx cap sync ios
```

For local development, the default `http://localhost:5555` works with the NSAppTransportSecurity exception configured in Info.plist.

## Project Structure

```
frontend/
├── ios/
│   └── App/
│       ├── App/
│       │   ├── Info.plist         # iOS app configuration
│       │   ├── AppDelegate.swift
│       │   └── SceneDelegate.swift
│       ├── App.xcodeproj          # Xcode project
│       └── CapApp-SPM/
│           └── Package.swift      # Swift Package Manager dependencies
├── capacitor.config.ts            # Capacitor configuration
└── package.json
```

## Key Files

### Info.plist Configuration

The `Info.plist` includes:

- **Location permissions:**
  - `NSLocationWhenInUseUsageDescription` - Foreground location access
  - `NSLocationAlwaysAndWhenInUseUsageDescription` - Background location access

- **Background modes:**
  - `UIBackgroundModes` includes `location` and `fetch`

- **App Transport Security:**
  - Localhost HTTP allowed for development

### Capacitor Plugins

The app uses these native plugins:

| Plugin | Purpose |
|--------|---------|
| `@capacitor/geolocation` | Foreground location |
| `@capacitor-community/background-geolocation` | Background location tracking |
| `capacitor-secure-storage-plugin` | iOS Keychain for tokens |
| `@capacitor-community/apple-sign-in` | Sign in with Apple |

## Apple Developer Setup

### 1. Create an App ID

1. Go to [Apple Developer Portal](https://developer.apple.com/account/resources/identifiers/list)
2. Click **+** to create a new identifier
3. Select **App IDs** → **Continue**
4. Select **App** → **Continue**
5. Enter:
   - Description: "Job Site Mileage Tracker"
   - Bundle ID: `com.rafaelipuente.mileagetracker` (must match `capacitor.config.ts`)
6. Enable capabilities:
   - ✅ Sign In with Apple
   - ✅ Push Notifications (optional, for future use)
7. Click **Register**

### 2. Enable Sign in with Apple

1. In your App ID settings, ensure **Sign In with Apple** is enabled
2. In Xcode, go to **Signing & Capabilities** → **+ Capability** → **Sign in with Apple**

### 3. Create a Provisioning Profile

1. Go to **Profiles** in the Developer Portal
2. Click **+** → **iOS App Development**
3. Select your App ID and development certificates
4. Download and install in Xcode

## TestFlight Submission

### 1. Archive the App

1. In Xcode, select **Any iOS Device (arm64)** as the target
2. Go to **Product** → **Archive**
3. Wait for the archive to complete

### 2. Upload to App Store Connect

1. In the Organizer window, select your archive
2. Click **Distribute App**
3. Select **App Store Connect** → **Upload**
4. Follow the prompts

### 3. Configure in App Store Connect

1. Go to [App Store Connect](https://appstoreconnect.apple.com)
2. Select your app → **TestFlight**
3. Fill in required metadata:
   - Beta App Description
   - Contact Info
   - Privacy Policy URL

### 4. Privacy Strings

When submitting, Apple requires privacy manifest entries. The app collects:

| Data Type | Purpose | Required Disclosure |
|-----------|---------|---------------------|
| Location | Mileage tracking | Yes - "To track job site visits and calculate driving distances" |
| Email | Account creation | Yes - "For account authentication" |

## Common Issues

### "Signing for 'App' requires a development team"

1. Open Xcode
2. Select your project → **Signing & Capabilities**
3. Select your Apple Developer team

### "No matching provisioning profiles found"

1. In Xcode, select **Automatically manage signing**
2. Or create and download a profile from the Developer Portal

### App won't connect to localhost API

The app includes NSAppTransportSecurity exceptions for localhost. If it still fails:

1. Ensure the backend is running on port 5555
2. Check that `VITE_API_URL` is not overriding to HTTPS
3. Rebuild: `npm run cap:ios`

### Background location not working

1. Verify `UIBackgroundModes` includes `location` in Info.plist
2. Grant "Always" location permission when prompted
3. Test on a real device (simulator has limited background support)

## Run on your iPhone

The owner's iPhone 16 Pro (UDID `00008140-000E1104260B001C`) is the device this project is built for. Developer Mode on that phone is already enabled. The Mac must be able to see it as connected (`xcrun devicectl list devices`). If the state is `unavailable`, unlock the phone, keep it plugged in, and tap Trust if iOS asks.

### API URL

`Info.plist` already has When In Use and Always location strings, and `UIBackgroundModes` includes `location`.

The app's API base is baked in at build time:

- `VITE_API_URL` is what the React app calls
- `CAPACITOR_API_URL` is read by `capacitor.config.ts`

Point both at the hosted HTTPS API. Move `frontend/.env.local` aside before `npm run build` so dev auto-login is not included. He creates a real account on the phone.

The hosted API is https://mileage-tracker-api-5yan.onrender.com. It uses the free Render web service and the free Postgres database `mileage-tracker-db`. Free Render web services cold-start after about 15 minutes idle; the phone keeps unsynced taps until the API responds.

Rebuild and reinstall:

```bash
cd frontend
VITE_API_URL=https://mileage-tracker-api-5yan.onrender.com \
CAPACITOR_API_URL=https://mileage-tracker-api-5yan.onrender.com \
npm run build
npx cap sync ios
cd ios/App
xcodebuild -project App.xcodeproj -scheme App -configuration Debug \
  -destination 'id=00008140-000E1104260B001C' \
  -allowProvisioningUpdates \
  DEVELOPMENT_TEAM=5264FZA3B7 CODE_SIGN_STYLE=Automatic \
  -derivedDataPath build
xcrun devicectl device install app --device 00008140-000E1104260B001C \
  build/Build/Products/Debug-iphoneos/App.app
xcrun devicectl device process launch --device 00008140-000E1104260B001C \
  com.rafaelipuente.mileagetracker
```

Sign with personal team `5264FZA3B7` (`Apple Development: rafaelipuente@gmail.com`). On a free personal team, iOS deletes the app about 7 days after install. Rebuild and reinstall to keep using it. After install, trust the developer in Settings → General → VPN & Device Management.

### What is saved without a network

The home screen does not record a GPS trail while the phone is in a pocket. Tapping Start saves one location. Tapping Stop closes that stop. Miles are the driving route between those stops, calculated on the server. If the API is asleep or there is no signal, those taps are written to storage on the phone and sent later with the original times. A drive that was never tapped is not logged.

## Testing on Real Device

1. Connect your iPhone via USB
2. Select your device in Xcode's device dropdown
3. Trust your computer on the device
4. Click Run

For development builds, your device must be registered in your Developer Portal.

## Environment Variables

### Frontend

| Variable | Default | Description |
|----------|---------|-------------|
| `VITE_API_URL` | `http://localhost:5555` | Backend API URL |

### Backend

| Variable | Example | Description |
|----------|---------|-------------|
| `CORS_ORIGINS` | See below | Comma-separated allowed origins |
| `APPLE_CLIENT_ID` | `com.rafaelipuente.mileagetracker` | Bundle ID for Sign in with Apple |

### CORS Configuration for iOS

When running in the iOS Simulator or on a device, Capacitor apps make requests from the `capacitor://` scheme. Add these origins to your backend's `CORS_ORIGINS`:

```bash
# In backend/.env
CORS_ORIGINS=http://localhost:3333,http://localhost:5173,capacitor://localhost,capacitor://com.rafaelipuente.mileagetracker
```

- `capacitor://localhost` - iOS Simulator
- `capacitor://com.rafaelipuente.mileagetracker` - Physical device builds

See `backend/.env.example` for the full configuration.

## Commands Reference

```bash
# Build web and sync to iOS
npm run cap:ios

# Just open Xcode (after previous sync)
npm run cap:ios:open

# Sync changes without rebuild
npm run cap:sync
```
