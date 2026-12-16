/**
 * Browser-based position provider using navigator.geolocation.
 */

import type { Position, PositionError, PermissionStatus, PositionProvider } from '../types';

/**
 * Default position provider using the browser's Geolocation API.
 */
export class BrowserPositionProvider implements PositionProvider {
  private watchId: number | null = null;
  private options: PositionOptions;

  constructor(options?: PositionOptions) {
    this.options = {
      enableHighAccuracy: true,
      maximumAge: 10000,
      timeout: 30000,
      ...options,
    };
  }

  start(
    onPosition: (position: Position) => void,
    onError: (error: PositionError) => void
  ): void {
    if (!('geolocation' in navigator)) {
      onError({
        code: 'POSITION_UNAVAILABLE',
        message: 'Geolocation is not supported by this browser',
      });
      return;
    }

    if (this.watchId !== null) {
      this.stop();
    }

    this.watchId = navigator.geolocation.watchPosition(
      (geoPosition) => {
        onPosition(this.convertPosition(geoPosition));
      },
      (geoError) => {
        onError(this.convertError(geoError));
      },
      this.options
    );
  }

  stop(): void {
    if (this.watchId !== null) {
      navigator.geolocation.clearWatch(this.watchId);
      this.watchId = null;
    }
  }

  async permissionStatus(): Promise<PermissionStatus> {
    if (!('permissions' in navigator)) {
      return 'prompt';
    }

    try {
      const result = await navigator.permissions.query({ name: 'geolocation' });
      return result.state as PermissionStatus;
    } catch {
      return 'prompt';
    }
  }

  private convertPosition(geoPosition: GeolocationPosition): Position {
    return {
      lat: geoPosition.coords.latitude,
      lng: geoPosition.coords.longitude,
      accuracy_m: geoPosition.coords.accuracy,
      speed_mps: geoPosition.coords.speed ?? undefined,
      recorded_at: new Date(geoPosition.timestamp),
    };
  }

  private convertError(geoError: GeolocationPositionError): PositionError {
    const codeMap: Record<number, PositionError['code']> = {
      1: 'PERMISSION_DENIED',
      2: 'POSITION_UNAVAILABLE',
      3: 'TIMEOUT',
    };

    return {
      code: codeMap[geoError.code] || 'UNKNOWN',
      message: geoError.message,
    };
  }
}
