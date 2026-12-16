# Agent sync — Job Site Mileage Tracker

Updated: 2026-12-16 (coordination agent)

## Source of truth (phone testing)

**This public GitHub `main`** is the source of truth for iPhone builds right now:

https://github.com/rafaelipuente/job-site-mileage-tracker

Latest verified HEAD when this note was written: `fca6eac` (*docs: point the iPhone build at the personal team*).

Do **not** invent a second database. Phone builds must keep using the existing Render Postgres (`mileage-tracker-db` / live API below).

## What this GitHub tree already has

| Item | Status on GitHub `main` |
| --- | --- |
| Offline Start/Stop queue | Yes — `frontend/src/services/driveQueue.ts` |
| Live Render API | Yes — `https://mileage-tracker-api-5yan.onrender.com` |
| iOS bundle id | Yes — `com.rafaelipuente.mileagetracker` |
| Signing team notes | Yes — personal team `5264FZA3B7` in README / `docs/IOS.md` |
| Liquid Glass UI | Yes — `frontend/src/index.css` design tokens |
| Postgres | Yes — Render free Postgres via `render.yaml` |
| Apple Sign-In | Yes |
| Google Sign-In | **No** — not in this tree |

Phone install / rebuild instructions in `README.md` and `docs/IOS.md` match the unique bundle id and personal team above. Rebuild from **this** GitHub tree to get the offline queue and unique bundle id.

## Origin copy (not merged here)

A separate Origin new-project agent owns another copy of the app:

- Agent: https://cursor.com/agents/bc-4399b9b4-d83c-532a-8b8b-cbe465f57b55
- That agent added Google Sign-In on an Origin remote that is **not** merged into this GitHub repo.
- Origin is missing (vs GitHub): offline queue, Render phone wiring, unique bundle id, employer/phone install docs.

Until the repos are intentionally merged, treat GitHub `main` as the phone build target and Origin as the Google Sign-In workstream only.

## Agents visible on this GitHub repo (2026-12-16)

Listed via `cursor-cloud list-cloud-agents` (include archived) for this environment:

| Name | bcId | URL | Notes |
| --- | --- | --- | --- |
| Sync with GitHub agent (this run) | `bc-22924a0b-ff74-598a-88dc-e962154b91d5` | https://cursor.com/agents/bc-22924a0b-ff74-598a-88dc-e962154b91d5 | Coordination only |
| Home screen exploration | `bc-b0cc8781-82f2-50df-bc3d-61eb8bd6fe89` | https://cursor.com/agents/bc-b0cc8781-82f2-50df-bc3d-61eb8bd6fe89 | Read-only explore of Home/Start UI; idle; no PR |
| Start execution visual feedback | `bc-01a27d2c-0a12-7df6-ab9d-521718a82fb0` | https://cursor.com/agents/bc-01a27d2c-0a12-7df6-ab9d-521718a82fb0 | Mobile; in-progress “active session” UI clarity; not on `main` yet |

The Origin parent agent above was **not accessible** from this GitHub environment’s `batch-fetch-details`.

Earlier Dec 15 phone/Render/offline/bundle-id commits already sit on GitHub `main`; they are not represented by a separate live agent in the current list.

## Exact next step for Rafael (iPhone)

1. Use **this GitHub repo `main`** (not the Origin remote).
2. On the Mac: pull latest `main`, then rebuild/install with the README iPhone block (`VITE_API_URL` / `CAPACITOR_API_URL` → Render API, `DEVELOPMENT_TEAM=5264FZA3B7`, bundle id `com.rafaelipuente.mileagetracker`).
3. Expect email/password + Apple Sign-In only until Google Sign-In is ported from Origin into this repo.
4. Do not stand up another Postgres — keep the existing Render DB.
