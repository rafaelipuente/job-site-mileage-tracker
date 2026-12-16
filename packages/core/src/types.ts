/**
 * Core type definitions for the mileage tracker SDK.
 */

/**
 * A geographic position with metadata.
 */
export interface Position {
  lat: number;
  lng: number;
  accuracy_m: number;
  speed_mps?: number;
  recorded_at: Date;
}

/**
 * Error from the position provider.
 */
export interface PositionError {
  code: 'PERMISSION_DENIED' | 'POSITION_UNAVAILABLE' | 'TIMEOUT' | 'UNKNOWN';
  message: string;
}

/**
 * Permission status for location access.
 */
export type PermissionStatus = 'granted' | 'denied' | 'prompt';

/**
 * Interface for pluggable position providers.
 * Implement this to use a custom location source (e.g., Capacitor, Cordova).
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
   * Get current permission status for location access.
   */
  permissionStatus(): Promise<PermissionStatus>;
}

/**
 * A saved location.
 */
export interface SavedLocation {
  id: string;
  lat: number;
  lng: number;
  address: string;
  source: 'manual' | 'auto_dwell' | 'stop_start';
  saved_at: Date;
}

/**
 * A passed address (drove via).
 */
export interface PassedAddress {
  id: string;
  address: string;
  lat: number;
  lng: number;
  recorded_at: Date;
}

/**
 * A workday summary.
 */
export interface Workday {
  id: string;
  date: string;
  started_at: Date | null;
  ended_at: Date | null;
  stops: Stop[];
  legs: Leg[];
  total_miles: number;
  total_duration_minutes: number;
}

/**
 * A stop during the workday.
 */
export interface Stop {
  id: string;
  seq: number;
  arrived_at: Date;
  left_at: Date | null;
  lat: number;
  lng: number;
  address: string;
  source: string;
  duration_minutes: number | null;
}

/**
 * A leg (travel segment) between stops.
 */
export interface Leg {
  from_stop_id: string;
  to_stop_id: string;
  miles: number;
  method: 'routing' | 'haversine';
}

/**
 * Configuration for the MileageTracker client.
 */
export interface MileageTrackerConfig {
  /**
   * The base URL of the mileage tracker API.
   * @default 'https://api.mileagetracker.com'
   */
  baseUrl?: string;

  /**
   * Publishable API key (pk_live_* or pk_test_*).
   */
  publishableKey: string;

  /**
   * Function to get the current embed token.
   * Called when making API requests and when the token expires.
   */
  getToken: () => Promise<string>;

  /**
   * Callback when the token expires and needs refresh.
   */
  onTokenExpired?: () => Promise<string>;

  /**
   * Position provider to use. Defaults to BrowserPositionProvider.
   */
  positionProvider?: PositionProvider;

  /**
   * Interval in milliseconds between position uploads.
   * @default 5000 (5 seconds)
   */
  uploadInterval?: number;
}

/**
 * Tracking status.
 */
export type TrackingStatus = 'idle' | 'starting' | 'tracking' | 'stopping' | 'error';

/**
 * Speed status for UI feedback.
 */
export interface SpeedStatus {
  isMoving: boolean;
  speedMph: number | null;
  canSave: boolean;
}

/**
 * Event types emitted by the tracker.
 */
export interface TrackerEvents {
  position: Position;
  error: PositionError;
  statusChange: TrackingStatus;
  speedChange: SpeedStatus;
  locationSaved: SavedLocation;
  dwellDetected: SavedLocation;
}

/**
 * Error codes from the API.
 */
export type ApiErrorCode =
  | 'invalid_token'
  | 'origin_not_allowed'
  | 'moving_too_fast'
  | 'duplicate_location'
  | 'scope_required'
  | 'unknown';

/**
 * API error response.
 */
export class MileageTrackerError extends Error {
  constructor(
    message: string,
    public code: ApiErrorCode,
    public status: number
  ) {
    super(message);
    this.name = 'MileageTrackerError';
  }
}
