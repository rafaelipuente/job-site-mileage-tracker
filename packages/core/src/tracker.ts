/**
 * Main MileageTracker class for tracking and saving locations.
 */

import { MileageTrackerApi } from './api';
import { BrowserPositionProvider } from './providers/browser';
import type {
  Position,
  PositionProvider,
  MileageTrackerConfig,
  TrackingStatus,
  SpeedStatus,
  SavedLocation,
  TrackerEvents,
  Workday,
} from './types';

type EventHandler<T> = (data: T) => void;

const DEFAULT_UPLOAD_INTERVAL = 5000;
const MPS_TO_MPH = 2.23694;

/**
 * Generate a UUID v4.
 */
function uuid(): string {
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    const v = c === 'x' ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

export class MileageTracker {
  private api: MileageTrackerApi;
  private positionProvider: PositionProvider;
  private uploadInterval: number;
  private status: TrackingStatus = 'idle';
  private currentWorkdayId: string | null = null;
  private currentStopId: string | null = null;
  private pendingPositions: Array<Position & { client_point_id: string }> = [];
  private uploadTimer: ReturnType<typeof setInterval> | null = null;
  private lastPosition: Position | null = null;
  private speedMph: number | null = null;
  private eventHandlers: Map<keyof TrackerEvents, Set<EventHandler<unknown>>> = new Map();

  constructor(config: MileageTrackerConfig) {
    this.api = new MileageTrackerApi(config);
    this.positionProvider = config.positionProvider ?? new BrowserPositionProvider();
    this.uploadInterval = config.uploadInterval ?? DEFAULT_UPLOAD_INTERVAL;
  }

  /** Get current tracking status */
  getStatus(): TrackingStatus {
    return this.status;
  }

  /** Get last known position */
  getLastPosition(): Position | null {
    return this.lastPosition;
  }

  /** Get current speed status */
  getSpeedStatus(): SpeedStatus {
    return {
      isMoving: this.speedMph !== null && this.speedMph >= 25,
      speedMph: this.speedMph,
      canSave: this.speedMph === null || this.speedMph < 25,
    };
  }

  /** Check permission status */
  async checkPermission(): Promise<'granted' | 'denied' | 'prompt'> {
    return this.positionProvider.permissionStatus();
  }

  /** Start tracking */
  async startTracking(): Promise<void> {
    if (this.status === 'tracking' || this.status === 'starting') {
      return;
    }

    this.setStatus('starting');

    return new Promise((resolve, reject) => {
      let firstPosition = true;

      this.positionProvider.start(
        async (position) => {
          this.handlePosition(position);

          if (firstPosition) {
            firstPosition = false;
            try {
              const result = await this.api.startTracking(position);
              this.currentWorkdayId = result.workday_id;
              this.currentStopId = result.stop_id;
              this.setStatus('tracking');
              this.startUploadTimer();
              resolve();
            } catch (error) {
              this.setStatus('error');
              this.positionProvider.stop();
              reject(error);
            }
          }
        },
        (error) => {
          this.emit('error', error);
          if (firstPosition) {
            this.setStatus('error');
            reject(new Error(error.message));
          }
        }
      );
    });
  }

  /** Stop tracking */
  async stopTracking(): Promise<void> {
    if (this.status !== 'tracking') {
      return;
    }

    this.setStatus('stopping');

    try {
      this.positionProvider.stop();
      this.stopUploadTimer();

      if (this.pendingPositions.length > 0 && this.currentWorkdayId) {
        await this.uploadPendingPositions();
      }

      if (this.currentStopId) {
        await this.api.stopTracking(this.currentStopId);
      }

      this.currentWorkdayId = null;
      this.currentStopId = null;
      this.setStatus('idle');
    } catch (error) {
      this.setStatus('error');
      throw error;
    }
  }

  /** Save current location manually */
  async saveLocation(): Promise<SavedLocation> {
    if (!this.lastPosition) {
      throw new Error('No position available');
    }

    const location = await this.api.saveLocation(this.lastPosition);
    this.emit('locationSaved', location);
    return location;
  }

  /** Get today's workday */
  async getToday(): Promise<Workday | null> {
    return this.api.getToday();
  }

  /** Get today's saved locations */
  async getTodayLocations(): ReturnType<MileageTrackerApi['getTodayLocations']> {
    return this.api.getTodayLocations();
  }

  /** Subscribe to events */
  on<K extends keyof TrackerEvents>(
    event: K,
    handler: EventHandler<TrackerEvents[K]>
  ): () => void {
    if (!this.eventHandlers.has(event)) {
      this.eventHandlers.set(event, new Set());
    }
    this.eventHandlers.get(event)!.add(handler as EventHandler<unknown>);

    return () => {
      this.eventHandlers.get(event)?.delete(handler as EventHandler<unknown>);
    };
  }

  /** Cleanup and stop tracking */
  destroy(): void {
    this.positionProvider.stop();
    this.stopUploadTimer();
    this.api.clearToken();
    this.eventHandlers.clear();
  }

  private handlePosition(position: Position): void {
    this.lastPosition = position;
    this.speedMph = position.speed_mps != null ? position.speed_mps * MPS_TO_MPH : null;

    this.emit('position', position);
    this.emit('speedChange', this.getSpeedStatus());

    if (this.currentWorkdayId) {
      this.pendingPositions.push({
        ...position,
        client_point_id: uuid(),
      });
    }
  }

  private setStatus(status: TrackingStatus): void {
    this.status = status;
    this.emit('statusChange', status);
  }

  private emit<K extends keyof TrackerEvents>(event: K, data: TrackerEvents[K]): void {
    this.eventHandlers.get(event)?.forEach((handler) => {
      try {
        handler(data);
      } catch (error) {
        console.error(`Error in ${event} handler:`, error);
      }
    });
  }

  private startUploadTimer(): void {
    this.uploadTimer = setInterval(() => {
      this.uploadPendingPositions().catch(console.error);
    }, this.uploadInterval);
  }

  private stopUploadTimer(): void {
    if (this.uploadTimer) {
      clearInterval(this.uploadTimer);
      this.uploadTimer = null;
    }
  }

  private async uploadPendingPositions(): Promise<void> {
    if (!this.currentWorkdayId || this.pendingPositions.length === 0) {
      return;
    }

    const positionsToUpload = [...this.pendingPositions];
    this.pendingPositions = [];

    try {
      const result = await this.api.uploadPositions(this.currentWorkdayId, positionsToUpload);
      
      for (const location of result.dwell_locations) {
        this.emit('dwellDetected', location);
      }
    } catch (error) {
      this.pendingPositions.unshift(...positionsToUpload);
      throw error;
    }
  }
}
