import { describe, expect, it } from "vitest";
import {
  captureStart,
  captureStop,
  flushDriveQueue,
  loadDriveQueue,
  trackingLooksActive,
  type DriveApi,
  type DriveOp,
  type KeyValueStore,
} from "./driveQueue";

function memoryStore(): KeyValueStore {
  const data = new Map<string, string>();
  return {
    getItem: (key) => data.get(key) ?? null,
    setItem: (key, value) => {
      data.set(key, value);
    },
  };
}

function failure(status: number, message = "nope"): Error {
  const error = new Error(message) as Error & { status: number };
  error.status = status;
  return error;
}

describe("drive queue", () => {
  it("keeps a start tap when the network fails and restores it from storage", async () => {
    const store = memoryStore();
    const api: DriveApi = {
      startStop: async () => {
        throw new TypeError("Failed to fetch");
      },
      stopStop: async () => {},
      findActiveStop: async () => null,
    };

    const result = await captureStart(
      { lat: 47.6, lng: -122.3, accuracy_m: 8, recordedAt: new Date("2026-12-15T16:00:00Z") },
      api,
      store
    );

    expect(result.queued).toBe(true);
    const saved = loadDriveQueue(store);
    expect(saved).toHaveLength(1);
    expect(saved[0]).toMatchObject({
      kind: "start",
      lat: 47.6,
      lng: -122.3,
      recorded_at: "2026-12-15T16:00:00.000Z",
    });
    expect(trackingLooksActive(false, saved)).toBe(true);
  });

  it("does not queue a rejected start", async () => {
    const store = memoryStore();
    const api: DriveApi = {
      startStop: async () => {
        throw failure(400, "bad");
      },
      stopStop: async () => {},
      findActiveStop: async () => null,
    };

    await expect(
      captureStart({ lat: 1, lng: 2, accuracy_m: 3 }, api, store)
    ).rejects.toThrow("bad");
    expect(loadDriveQueue(store)).toEqual([]);
  });

  it("uploads a queued start and stop in order, keeping the original times", async () => {
    const store = memoryStore();
    const calls: string[] = [];
    let stopId = "";
    const api: DriveApi = {
      startStop: async (req) => {
        calls.push(`start:${req.arrived_at}`);
        if (calls.length === 1) throw new TypeError("Failed to fetch");
        stopId = "stop-1";
        return { id: stopId, lat: req.lat, lng: req.lng };
      },
      stopStop: async (id, leftAt) => {
        calls.push(`stop:${id}:${leftAt}`);
      },
      findActiveStop: async () => null,
    };

    await captureStart(
      { lat: 47.6, lng: -122.3, accuracy_m: 5, recordedAt: new Date("2026-12-15T16:00:00Z") },
      api,
      store
    );
    await captureStop(
      { recordedAt: new Date("2026-12-15T18:30:00Z") },
      api,
      store
    );
    expect(trackingLooksActive(false, loadDriveQueue(store))).toBe(false);

    const flushed = await flushDriveQueue(api, store);
    expect(flushed).toEqual({ synced: 2, remaining: 0 });
    expect(calls).toEqual([
      "start:2026-12-15T16:00:00.000Z",
      "start:2026-12-15T16:00:00.000Z",
      "stop:stop-1:2026-12-15T18:30:00.000Z",
    ]);
    expect(loadDriveQueue(store)).toEqual([]);
  });

  it("leaves the drive on the device when the upload fails again", async () => {
    const store = memoryStore();
    const queued: DriveOp = {
      id: "1",
      kind: "start",
      lat: 10,
      lng: 20,
      accuracy_m: 4,
      recorded_at: "2026-12-15T16:00:00.000Z",
      local_date: "2026-12-15",
    };
    store.setItem("mileage.driveQueue.v1", JSON.stringify([queued]));

    const api: DriveApi = {
      startStop: async () => {
        throw failure(503, "down");
      },
      stopStop: async () => {},
      findActiveStop: async () => null,
    };

    const flushed = await flushDriveQueue(api, store);
    expect(flushed.remaining).toBe(1);
    expect(loadDriveQueue(store)).toEqual([queued]);
  });

  it("treats an already-created nearby stop as uploaded", async () => {
    const store = memoryStore();
    store.setItem(
      "mileage.driveQueue.v1",
      JSON.stringify([
        {
          id: "1",
          kind: "start",
          lat: 47.6,
          lng: -122.3,
          accuracy_m: 5,
          recorded_at: "2026-12-15T16:00:00.000Z",
          local_date: "2026-12-15",
        },
        {
          id: "2",
          kind: "stop",
          recorded_at: "2026-12-15T17:00:00.000Z",
        },
      ])
    );

    const stopped: string[] = [];
    const api: DriveApi = {
      startStop: async () => {
        throw failure(409, "already active");
      },
      stopStop: async (id) => {
        stopped.push(id);
      },
      findActiveStop: async () => ({ id: "existing", lat: 47.6, lng: -122.3 }),
    };

    const flushed = await flushDriveQueue(api, store);
    expect(flushed).toEqual({ synced: 2, remaining: 0 });
    expect(stopped).toEqual(["existing"]);
  });

  it("remembers the server id if the stop upload fails after the start succeeds", async () => {
    const store = memoryStore();
    store.setItem(
      "mileage.driveQueue.v1",
      JSON.stringify([
        {
          id: "1",
          kind: "start",
          lat: 47.6,
          lng: -122.3,
          accuracy_m: 5,
          recorded_at: "2026-12-15T16:00:00.000Z",
          local_date: "2026-12-15",
        },
        {
          id: "2",
          kind: "stop",
          recorded_at: "2026-12-15T17:00:00.000Z",
        },
      ])
    );

    let starts = 0;
    const api: DriveApi = {
      startStop: async () => {
        starts += 1;
        return { id: "stop-9", lat: 47.6, lng: -122.3 };
      },
      stopStop: async () => {
        throw new TypeError("Failed to fetch");
      },
      findActiveStop: async () => null,
    };

    await flushDriveQueue(api, store);
    const remaining = loadDriveQueue(store);
    expect(remaining).toEqual([
      expect.objectContaining({ kind: "stop", stop_id: "stop-9" }),
    ]);

    api.stopStop = async () => {};
    const second = await flushDriveQueue(api, store);
    expect(second.remaining).toBe(0);
    expect(starts).toBe(1);
  });
});
