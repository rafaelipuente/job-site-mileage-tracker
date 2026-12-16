# Development Phases

## Phase 1: Core Tap-to-Track (Online) ✅ COMPLETE

**Goal**: Deployed MVP where owner can log a real day of 3+ stops from phone.

### Features Delivered

- [x] User authentication (signup, login, logout)
- [x] JWT access tokens + httpOnly refresh cookies
- [x] Rate-limited login
- [x] Start/stop button with GPS location
- [x] Server-side reverse geocoding (Nominatim, Mapbox fallback)
- [x] Automatic mileage calculation between stops (OSRM, haversine fallback)
- [x] Today timeline view with stops and legs
- [x] Totals: hours on site, miles driven
- [x] PWA manifest and icons (installable on iPhone)
- [x] Mobile-first dark UI with haptic feedback
- [x] render.yaml for API + Postgres deployment

### Stop Point Criteria

- [x] Backend tests pass (35 tests)
- [x] Frontend tests pass (8 tests)
- [x] Frontend builds successfully
- [x] Documentation complete

---

## Phase 2: Route Trail + Auto-Dwell + Map

**Goal**: Visual route on map, auto-log stops after 5-min dwell.

### Planned Features

- [ ] Background GPS tracking while app foregrounded
- [ ] 5-minute dwell detection → auto-create stop
- [ ] Map view showing route trail
- [ ] Stop markers on map
- [ ] Polyline between stops

### Technical Notes

- Will need continuous geolocation watching
- Consider battery impact
- Map library: Mapbox GL or Leaflet

---

## Phase 3: End-of-Day Reports + History

**Goal**: Generate employer-ready reports, view past days.

### Planned Features

- [ ] End-of-day round-trip summary
- [ ] Edit stop addresses/times
- [ ] PDF report generation (hours + mileage)
- [ ] CSV export
- [ ] History view (past workdays)
- [ ] Date picker for history

### Technical Notes

- PDF generation: server-side (weasyprint) or client-side (jspdf)
- May need workday "finalize" action

---

## Phase 4: Offline Support

**Goal**: Full functionality without network.

### Planned Features

- [ ] IndexedDB queue for offline stops
- [ ] Idempotent sync on reconnect
- [ ] Service Worker app shell caching
- [ ] Offline indicator in UI
- [ ] Conflict resolution for synced data

### Technical Notes

- Need idempotency keys on mutations
- Consider CRDTs for conflict-free sync
- Background sync API where supported

---

## Phase 5: Native Wrapper + Advanced Features (Optional)

**Goal**: Background GPS on iOS, employer accounts.

### Planned Features

- [ ] Capacitor native wrapper
- [ ] Background GPS tracking
- [ ] Employer/admin accounts
- [ ] Team management
- [ ] IRS mileage rate calculator
- [ ] Push notifications

### Technical Notes

- iOS background location requires native capability
- Consider Expo as Capacitor alternative
- Employer tier likely needs billing (Stripe)

---

## Known Limitations

### iOS Safari/PWA Geolocation

iOS Safari and home-screen PWAs only receive geolocation updates while the app is **foregrounded**. There is no way to track location in the background without a native app wrapper.

**Workarounds**:
- Users must keep the app open while driving (screen on)
- Phase 5 native wrapper addresses this limitation

### Current Phase 1 Limitations

- No offline support
- No history view
- No reports/exports
- No map visualization
- No auto-dwell detection
