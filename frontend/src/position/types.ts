/**
 * Position data from a location provider.
 */
export interface Position {
  lat: number;
  lng: number;
  accuracy_m: number;
  speed_mps?: number;
  recorded_at: Date;
}

/**
 * Error from a location provider.
 */
export interface PositionError {
  code: "PERMISSION_DENIED" | "POSITION_UNAVAILABLE" | "TIMEOUT" | "UNKNOWN";
  message: string;
}

/**
 * Permission status for location access.
 */
export type PermissionStatus = "granted" | "denied" | "prompt";

/**
 * Interface for pluggable location providers.
 *
 * Implementations:
 * - BrowserPositionProvider: Uses navigator.geolocation
 * - MockPositionProvider: For testing (test-only)
 * - CapacitorPositionProvider: For native iOS/Android (see INTEGRATION.md)
 */
export interface PositionProvider {
  /**
   * Start watching position updates.
   * @param onPosition Called when a new position is available
   * @param onError Called when an error occurs
   */
  start(
    onPosition: (position: Position) => void,
    onError: (error: PositionError) => void
  ): void;

  /**
   * Stop watching position updates.
   */
  stop(): void;

  /**
   * Check current permission status.
   */
  permissionStatus(): Promise<PermissionStatus>;
}
