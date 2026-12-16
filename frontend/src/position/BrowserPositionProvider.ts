import type { PositionProvider, Position, PositionError, PermissionStatus } from "./types";

/**
 * Position provider using the browser's Geolocation API.
 */
export class BrowserPositionProvider implements PositionProvider {
  private watchId: number | null = null;
  private options: PositionOptions;

  constructor(options?: PositionOptions) {
    this.options = {
      enableHighAccuracy: true,
      timeout: 30000,
      maximumAge: 5000,
      ...options,
    };
  }

  start(
    onPosition: (position: Position) => void,
    onError: (error: PositionError) => void
  ): void {
    if (!navigator.geolocation) {
      onError({
        code: "POSITION_UNAVAILABLE",
        message: "Geolocation is not supported by this browser",
      });
      return;
    }

    this.watchId = navigator.geolocation.watchPosition(
      (geoPosition) => {
        onPosition({
          lat: geoPosition.coords.latitude,
          lng: geoPosition.coords.longitude,
          accuracy_m: geoPosition.coords.accuracy,
          speed_mps: geoPosition.coords.speed ?? undefined,
          recorded_at: new Date(geoPosition.timestamp),
        });
      },
      (geoError) => {
        onError(this.mapGeolocationError(geoError));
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
    if (!navigator.permissions) {
      return "prompt";
    }

    try {
      const result = await navigator.permissions.query({ name: "geolocation" });
      return result.state as PermissionStatus;
    } catch {
      return "prompt";
    }
  }

  private mapGeolocationError(error: GeolocationPositionError): PositionError {
    switch (error.code) {
      case error.PERMISSION_DENIED:
        return { code: "PERMISSION_DENIED", message: error.message || "Location access denied" };
      case error.POSITION_UNAVAILABLE:
        return { code: "POSITION_UNAVAILABLE", message: error.message || "Location unavailable" };
      case error.TIMEOUT:
        return { code: "TIMEOUT", message: error.message || "Location request timed out" };
      default:
        return { code: "UNKNOWN", message: error.message || "Unknown error" };
    }
  }
}
