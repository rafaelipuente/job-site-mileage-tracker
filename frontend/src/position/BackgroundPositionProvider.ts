/**
 * Background position provider using @capacitor-community/background-geolocation.
 *
 * This provider enables REAL background location tracking on iOS with:
 * - Background mode notification (iOS 14+)
 * - On-device buffering for offline/batch upload
 * - Idempotent position submission via client_point_id
 *
 * Requirements:
 * 1. Add NSLocationWhenInUseUsageDescription to Info.plist
 * 2. Add NSLocationAlwaysAndWhenInUseUsageDescription to Info.plist
 * 3. Add UIBackgroundModes = ["location"] to Info.plist
 */

import type { PositionProvider, Position, PositionError, PermissionStatus } from "./types";
import { Capacitor, registerPlugin } from "@capacitor/core";
import type {
  BackgroundGeolocationPlugin,
  Location,
  CallbackError,
} from "@capacitor-community/background-geolocation";

const BackgroundGeolocation = registerPlugin<BackgroundGeolocationPlugin>(
  "BackgroundGeolocation"
);

export interface BackgroundPositionProviderOptions {
  /**
   * Distance filter in meters. Only report location changes >= this distance.
   * Default: 10m (reduces battery drain)
   */
  distanceFilter?: number;

  /**
   * Enable on-device buffering for batch upload.
   * Positions are stored locally and can be flushed to a callback.
   * Default: true
   */
  enableBuffering?: boolean;

  /**
   * Maximum positions to buffer before auto-flushing.
   * Default: 100
   */
  maxBufferSize?: number;

  /**
   * iOS background notification message.
   * Required for background tracking on iOS.
   */
  backgroundMessage?: string;

  /**
   * iOS background notification title.
   * Default: "Using your location"
   */
  backgroundTitle?: string;
}

interface BufferedPosition extends Position {
  clientPointId: string;
  uploadedAt?: Date;
}

/**
 * Background position provider for iOS native apps.
 *
 * Uses @capacitor-community/background-geolocation for true background tracking,
 * with on-device buffering for idempotent batch upload to the server.
 */
export class BackgroundPositionProvider implements PositionProvider {
  private watchId: string | null = null;
  private options: Required<BackgroundPositionProviderOptions>;
  private buffer: BufferedPosition[] = [];
  private onPositionCallback: ((position: Position) => void) | null = null;
  private onErrorCallback: ((error: PositionError) => void) | null = null;
  private isFlushingBuffer = false;

  constructor(options: BackgroundPositionProviderOptions = {}) {
    this.options = {
      distanceFilter: 10,
      enableBuffering: true,
      maxBufferSize: 100,
      backgroundMessage: "Recording your route for mileage tracking",
      backgroundTitle: "Mileage Tracker Active",
      ...options,
    };
  }

  async start(
    onPosition: (position: Position) => void,
    onError: (error: PositionError) => void
  ): Promise<void> {
    this.onPositionCallback = onPosition;
    this.onErrorCallback = onError;

    this.watchId = await BackgroundGeolocation.addWatcher(
      {
        backgroundMessage: this.options.backgroundMessage,
        backgroundTitle: this.options.backgroundTitle,
        requestPermissions: true,
        stale: false,
        distanceFilter: this.options.distanceFilter,
      },
      (location?: Location, error?: CallbackError) => {
        if (error) {
          this.handleError(error);
          return;
        }

        if (location) {
          const position: Position = {
            lat: location.latitude,
            lng: location.longitude,
            accuracy_m: location.accuracy,
            speed_mps: location.speed ?? undefined,
            recorded_at: location.time ? new Date(location.time) : new Date(),
          };

          if (this.options.enableBuffering) {
            this.bufferPosition(position);
          }

          this.onPositionCallback?.(position);
        }
      }
    );
  }

  async stop(): Promise<void> {
    if (this.watchId) {
      await BackgroundGeolocation.removeWatcher({ id: this.watchId });
      this.watchId = null;
    }
  }

  async permissionStatus(): Promise<PermissionStatus> {
    if (!Capacitor.isNativePlatform()) {
      return "denied";
    }

    const { Geolocation } = await import("@capacitor/geolocation");

    try {
      const status = await Geolocation.checkPermissions();

      switch (status.location) {
        case "granted":
          return "granted";
        case "denied":
          return "denied";
        default:
          return "prompt";
      }
    } catch {
      return "prompt";
    }
  }

  /**
   * Open the app's settings page so user can enable location permissions.
   */
  async openSettings(): Promise<void> {
    await BackgroundGeolocation.openSettings();
  }

  /**
   * Get buffered positions that haven't been uploaded yet.
   * Each position has a unique clientPointId for idempotent server submission.
   */
  getBuffer(): readonly BufferedPosition[] {
    return [...this.buffer];
  }

  /**
   * Clear positions from the buffer after successful upload.
   * @param clientPointIds The client_point_id values that were successfully uploaded
   */
  clearBufferedPositions(clientPointIds: string[]): void {
    const idsToRemove = new Set(clientPointIds);
    this.buffer = this.buffer.filter((p) => !idsToRemove.has(p.clientPointId));
  }

  /**
   * Flush buffered positions to a callback for batch upload.
   * Returns the positions with their clientPointIds for idempotent submission.
   *
   * @param uploader Callback that receives positions for batch upload.
   *                 Should return true if upload succeeded, false otherwise.
   */
  async flushBuffer(
    uploader: (positions: readonly BufferedPosition[]) => Promise<boolean>
  ): Promise<{ uploaded: number; remaining: number }> {
    if (this.isFlushingBuffer || this.buffer.length === 0) {
      return { uploaded: 0, remaining: this.buffer.length };
    }

    this.isFlushingBuffer = true;

    try {
      const toUpload = [...this.buffer];
      const success = await uploader(toUpload);

      if (success) {
        const uploadedIds = toUpload.map((p) => p.clientPointId);
        this.clearBufferedPositions(uploadedIds);
        return { uploaded: toUpload.length, remaining: this.buffer.length };
      }

      return { uploaded: 0, remaining: this.buffer.length };
    } finally {
      this.isFlushingBuffer = false;
    }
  }

  /**
   * Get buffer statistics
   */
  getBufferStats(): { count: number; oldestAt: Date | null; newestAt: Date | null } {
    if (this.buffer.length === 0) {
      return { count: 0, oldestAt: null, newestAt: null };
    }

    return {
      count: this.buffer.length,
      oldestAt: this.buffer[0].recorded_at,
      newestAt: this.buffer[this.buffer.length - 1].recorded_at,
    };
  }

  private bufferPosition(position: Position): void {
    const buffered: BufferedPosition = {
      ...position,
      clientPointId: this.generateClientPointId(position),
    };

    this.buffer.push(buffered);

    if (this.buffer.length > this.options.maxBufferSize) {
      this.buffer.shift();
    }
  }

  private generateClientPointId(position: Position): string {
    return `${position.recorded_at.getTime()}_${position.lat.toFixed(6)}_${position.lng.toFixed(6)}_${Math.random().toString(36).slice(2, 8)}`;
  }

  private handleError(err: Error & { code?: string }): void {
    const error = this.mapError(err);
    this.onErrorCallback?.(error);
  }

  private mapError(err: Error & { code?: string }): PositionError {
    const message = err.message.toLowerCase();
    const code = err.code?.toLowerCase() ?? "";

    if (
      message.includes("permission") ||
      message.includes("denied") ||
      code.includes("permission")
    ) {
      return { code: "PERMISSION_DENIED", message: err.message };
    }
    if (
      message.includes("unavailable") ||
      message.includes("not_supported")
    ) {
      return { code: "POSITION_UNAVAILABLE", message: err.message };
    }
    if (message.includes("timeout")) {
      return { code: "TIMEOUT", message: err.message };
    }

    return { code: "UNKNOWN", message: err.message };
  }
}
