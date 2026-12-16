/**
 * Position provider using Capacitor's Geolocation plugin.
 * 
 * This provider enables BACKGROUND location tracking on iOS,
 * which is not possible with the browser's Geolocation API.
 */
import type { PositionProvider, Position, PositionError, PermissionStatus } from "./types";
import { Geolocation } from "@capacitor/geolocation";

// Static import: Capacitor plugin proxies expose `then`, so returning one from an
// async function never resolves.
function getGeolocation() {
  return Geolocation;
}

export interface CapacitorPositionProviderOptions {
  /**
   * Enable high accuracy (GPS). Default: true
   */
  enableHighAccuracy?: boolean;
  
  /**
   * Minimum time between updates in milliseconds. Default: 5000
   */
  minimumUpdateInterval?: number;
}

/**
 * Position provider using Capacitor's Geolocation plugin.
 * 
 * To enable background location tracking on iOS:
 * 1. Add NSLocationWhenInUseUsageDescription to Info.plist
 * 2. Add NSLocationAlwaysAndWhenInUseUsageDescription to Info.plist
 * 3. Add "location" to UIBackgroundModes in Info.plist
 * 4. Request "always" permission when starting tracking
 */
export class CapacitorPositionProvider implements PositionProvider {
  private watchId: string | null = null;
  private options: CapacitorPositionProviderOptions;

  constructor(options: CapacitorPositionProviderOptions = {}) {
    this.options = {
      enableHighAccuracy: true,
      minimumUpdateInterval: 5000,
      ...options,
    };
  }

  async start(
    onPosition: (position: Position) => void,
    onError: (error: PositionError) => void
  ): Promise<void> {
    const geo = await getGeolocation();
    
    try {
      this.watchId = await geo.watchPosition(
        {
          enableHighAccuracy: this.options.enableHighAccuracy,
          minimumUpdateInterval: this.options.minimumUpdateInterval,
        },
        (position, err) => {
          if (err) {
            onError(this.mapError(err));
            return;
          }
          
          if (position) {
            onPosition({
              lat: position.coords.latitude,
              lng: position.coords.longitude,
              accuracy_m: position.coords.accuracy,
              speed_mps: position.coords.speed ?? undefined,
              recorded_at: new Date(position.timestamp),
            });
          }
        }
      );
    } catch (err) {
      onError(this.mapError(err));
    }
  }

  async stop(): Promise<void> {
    if (this.watchId) {
      const geo = await getGeolocation();
      await geo.clearWatch({ id: this.watchId });
      this.watchId = null;
    }
  }

  async permissionStatus(): Promise<PermissionStatus> {
    const geo = await getGeolocation();
    
    try {
      const status = await geo.checkPermissions();
      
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
   * Request location permissions.
   * 
   * For background tracking, you should request "always" permission
   * after explaining why it's needed.
   */
  async requestPermissions(): Promise<PermissionStatus> {
    const geo = await getGeolocation();
    
    try {
      const status = await geo.requestPermissions();
      return status.location as PermissionStatus;
    } catch {
      return "denied";
    }
  }

  private mapError(err: unknown): PositionError {
    if (err instanceof Error) {
      const message = err.message.toLowerCase();
      
      if (message.includes("permission") || message.includes("denied")) {
        return { code: "PERMISSION_DENIED", message: err.message };
      }
      if (message.includes("unavailable")) {
        return { code: "POSITION_UNAVAILABLE", message: err.message };
      }
      if (message.includes("timeout")) {
        return { code: "TIMEOUT", message: err.message };
      }
      
      return { code: "UNKNOWN", message: err.message };
    }
    
    return { code: "UNKNOWN", message: String(err) };
  }
}
