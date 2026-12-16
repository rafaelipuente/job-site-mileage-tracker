/**
 * Keeps start/stop taps on the device when the API cannot be reached,
 * then uploads them in order once the network is back.
 */

import { getToday, startStop, stopStop } from "../api/stops";

const QUEUE_KEY = "mileage.driveQueue.v1";
const NEAR_DEGREES = 0.0005;

export interface KeyValueStore {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
}

export interface StartOp {
  id: string;
  kind: "start";
  lat: number;
  lng: number;
  accuracy_m: number;
  recorded_at: string;
  local_date: string;
}

export interface StopOp {
  id: string;
  kind: "stop";
  recorded_at: string;
  stop_id?: string;
}

export type DriveOp = StartOp | StopOp;

export interface StartRequest {
  lat: number;
  lng: number;
  accuracy_m: number;
  arrived_at: string;
  local_date: string;
}

export interface ActiveStopRef {
  id: string;
  lat: number;
  lng: number;
}

export interface DriveApi {
  startStop(req: StartRequest): Promise<ActiveStopRef>;
  stopStop(stopId: string, leftAt: string): Promise<void>;
  findActiveStop(): Promise<ActiveStopRef | null>;
}

function defaultStore(): KeyValueStore {
  return localStorage;
}

function statusOf(error: unknown): number | null {
  if (
    error &&
    typeof error === "object" &&
    "status" in error &&
    typeof (error as { status: unknown }).status === "number"
  ) {
    return (error as { status: number }).status;
  }
  return null;
}

export function isRetryableFailure(error: unknown): boolean {
  const status = statusOf(error);
  if (status !== null) {
    return status === 408 || status === 429 || status >= 500;
  }
  if (error instanceof TypeError) return true;
  if (error instanceof Error) {
    return /failed to fetch|network|offline|load failed|aborted|internet/i.test(
      error.message
    );
  }
  return false;
}

export function formatLocalDate(date: Date): string {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, "0");
  const d = String(date.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function isDriveOp(value: unknown): value is DriveOp {
  if (!value || typeof value !== "object") return false;
  const op = value as {
    id?: unknown;
    kind?: unknown;
    recorded_at?: unknown;
    lat?: unknown;
    lng?: unknown;
    accuracy_m?: unknown;
    local_date?: unknown;
    stop_id?: unknown;
  };
  if (typeof op.id !== "string" || typeof op.recorded_at !== "string") return false;
  if (op.kind === "start") {
    return (
      typeof op.lat === "number" &&
      typeof op.lng === "number" &&
      typeof op.accuracy_m === "number" &&
      typeof op.local_date === "string"
    );
  }
  if (op.kind === "stop") {
    return op.stop_id === undefined || typeof op.stop_id === "string";
  }
  return false;
}

export function loadDriveQueue(store: KeyValueStore = defaultStore()): DriveOp[] {
  try {
    const raw = store.getItem(QUEUE_KEY);
    if (!raw) return [];
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed.filter(isDriveOp);
  } catch {
    return [];
  }
}

function saveQueue(queue: DriveOp[], store: KeyValueStore): void {
  store.setItem(QUEUE_KEY, JSON.stringify(queue));
}

export function enqueueDriveOp(
  op: DriveOp,
  store: KeyValueStore = defaultStore()
): DriveOp[] {
  const queue = [...loadDriveQueue(store), op];
  saveQueue(queue, store);
  return queue;
}

/** Replay queued taps on top of what the server already knows. */
export function trackingLooksActive(serverActive: boolean, queue: DriveOp[]): boolean {
  let active = serverActive;
  for (const op of queue) {
    if (op.kind === "start") active = true;
    if (op.kind === "stop") active = false;
  }
  return active;
}

export function localActiveSince(queue: DriveOp[]): string | null {
  let since: string | null = null;
  for (const op of queue) {
    if (op.kind === "start") since = op.recorded_at;
    if (op.kind === "stop") since = null;
  }
  return since;
}

function isNear(aLat: number, aLng: number, bLat: number, bLng: number): boolean {
  return Math.abs(aLat - bLat) <= NEAR_DEGREES && Math.abs(aLng - bLng) <= NEAR_DEGREES;
}

export async function captureStart(
  input: { lat: number; lng: number; accuracy_m: number; recordedAt?: Date },
  api: DriveApi,
  store: KeyValueStore = defaultStore()
): Promise<{ queued: boolean; stopId?: string }> {
  const recordedAt = input.recordedAt ?? new Date();
  const arrived_at = recordedAt.toISOString();
  const local_date = formatLocalDate(recordedAt);
  try {
    const created = await api.startStop({
      lat: input.lat,
      lng: input.lng,
      accuracy_m: input.accuracy_m,
      arrived_at,
      local_date,
    });
    return { queued: false, stopId: created.id };
  } catch (error) {
    if (!isRetryableFailure(error)) throw error;
    enqueueDriveOp(
      {
        id: crypto.randomUUID(),
        kind: "start",
        lat: input.lat,
        lng: input.lng,
        accuracy_m: input.accuracy_m,
        recorded_at: arrived_at,
        local_date,
      },
      store
    );
    return { queued: true };
  }
}

export async function captureStop(
  input: { stopId?: string; recordedAt?: Date },
  api: DriveApi,
  store: KeyValueStore = defaultStore()
): Promise<{ queued: boolean }> {
  const leftAt = (input.recordedAt ?? new Date()).toISOString();
  if (input.stopId) {
    try {
      await api.stopStop(input.stopId, leftAt);
      return { queued: false };
    } catch (error) {
      if (statusOf(error) === 409) return { queued: false };
      if (!isRetryableFailure(error)) throw error;
    }
  }
  enqueueDriveOp(
    {
      id: crypto.randomUUID(),
      kind: "stop",
      recorded_at: leftAt,
      ...(input.stopId ? { stop_id: input.stopId } : {}),
    },
    store
  );
  return { queued: true };
}

export async function flushDriveQueue(
  api: DriveApi,
  store: KeyValueStore = defaultStore()
): Promise<{ synced: number; remaining: number }> {
  const queue = loadDriveQueue(store);
  if (queue.length === 0) return { synced: 0, remaining: 0 };

  let synced = 0;
  let lastStarted: { id: string } | null = null;

  const keepRest = (fromIndex: number): DriveOp[] => queue.slice(fromIndex);

  for (let i = 0; i < queue.length; i++) {
    const op = queue[i];
    try {
      if (op.kind === "start") {
        try {
          const created = await api.startStop({
            lat: op.lat,
            lng: op.lng,
            accuracy_m: op.accuracy_m,
            arrived_at: op.recorded_at,
            local_date: op.local_date,
          });
          lastStarted = { id: created.id };
        } catch (error) {
          if (statusOf(error) === 409) {
            const active = await api.findActiveStop();
            if (active && isNear(active.lat, active.lng, op.lat, op.lng)) {
              lastStarted = { id: active.id };
            } else {
              throw error;
            }
          } else {
            throw error;
          }
        }
        synced += 1;
        continue;
      }

      const stopId = op.stop_id ?? lastStarted?.id;
      if (!stopId) {
        saveQueue(keepRest(i), store);
        return { synced, remaining: queue.length - i };
      }
      try {
        await api.stopStop(stopId, op.recorded_at);
      } catch (error) {
        if (statusOf(error) !== 409) {
          queue[i] = { ...op, stop_id: stopId };
          throw error;
        }
      }
      lastStarted = null;
      synced += 1;
    } catch {
      saveQueue(keepRest(i), store);
      return { synced, remaining: queue.length - i };
    }
  }

  saveQueue([], store);
  return { synced, remaining: 0 };
}

export function liveDriveApi(): DriveApi {
  return {
    async startStop(req) {
      const stop = await startStop(req.lat, req.lng, req.accuracy_m, {
        arrived_at: req.arrived_at,
        local_date: req.local_date,
        redirectOn401: false,
      });
      return { id: stop.id, lat: stop.lat, lng: stop.lng };
    },
    async stopStop(stopId, leftAt) {
      await stopStop(stopId, { left_at: leftAt, redirectOn401: false });
    },
    async findActiveStop() {
      const today = await getToday();
      if (!today?.active_stop) return null;
      return {
        id: today.active_stop.id,
        lat: today.active_stop.lat,
        lng: today.active_stop.lng,
      };
    },
  };
}
