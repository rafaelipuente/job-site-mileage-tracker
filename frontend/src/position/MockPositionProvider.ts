/**
 * Mock position provider for testing.
 * 
 * DO NOT use in production - this is for testing only.
 */
import type { PositionProvider, Position, PositionError, PermissionStatus } from "./types";

export interface MockPositionProviderOptions {
  /**
   * Initial position to emit.
   */
  initialPosition?: Position;
  
  /**
   * Whether to simulate permission denied.
   */
  simulateDenied?: boolean;
  
  /**
   * Whether to simulate position unavailable.
   */
  simulateUnavailable?: boolean;
  
  /**
   * Interval between position updates in ms.
   */
  updateInterval?: number;
}

/**
 * Mock position provider for testing.
 * 
 * @example
 * ```typescript
 * // In tests only
 * const mockProvider = new MockPositionProvider({
 *   initialPosition: { lat: 40.7128, lng: -74.006, accuracy_m: 10, recorded_at: new Date() }
 * });
 * 
 * mockProvider.start(
 *   (pos) => console.log('Got position:', pos),
 *   (err) => console.error('Error:', err)
 * );
 * 
 * // Simulate user moving
 * mockProvider.emitPosition({ lat: 40.7129, lng: -74.0061, accuracy_m: 10, recorded_at: new Date() });
 * 
 * // Simulate error
 * mockProvider.emitError({ code: 'TIMEOUT', message: 'Simulated timeout' });
 * ```
 */
export class MockPositionProvider implements PositionProvider {
  private options: MockPositionProviderOptions;
  private onPosition: ((position: Position) => void) | null = null;
  private onError: ((error: PositionError) => void) | null = null;
  private intervalId: ReturnType<typeof setInterval> | null = null;
  private lastPosition: Position | null = null;
  private permissionState: PermissionStatus = "granted";

  constructor(options: MockPositionProviderOptions = {}) {
    this.options = options;
    this.lastPosition = options.initialPosition ?? null;
    
    if (options.simulateDenied) {
      this.permissionState = "denied";
    }
  }

  start(
    onPosition: (position: Position) => void,
    onError: (error: PositionError) => void
  ): void {
    this.onPosition = onPosition;
    this.onError = onError;

    if (this.options.simulateDenied) {
      onError({ code: "PERMISSION_DENIED", message: "Simulated permission denied" });
      return;
    }

    if (this.options.simulateUnavailable) {
      onError({ code: "POSITION_UNAVAILABLE", message: "Simulated position unavailable" });
      return;
    }

    // Emit initial position if provided
    if (this.lastPosition) {
      onPosition(this.lastPosition);
    }

    // Set up interval for automatic updates if configured
    if (this.options.updateInterval && this.lastPosition) {
      this.intervalId = setInterval(() => {
        if (this.lastPosition && this.onPosition) {
          // Slight jitter to simulate real GPS
          const jitteredPosition: Position = {
            ...this.lastPosition,
            lat: this.lastPosition.lat + (Math.random() - 0.5) * 0.00001,
            lng: this.lastPosition.lng + (Math.random() - 0.5) * 0.00001,
            recorded_at: new Date(),
          };
          this.onPosition(jitteredPosition);
        }
      }, this.options.updateInterval);
    }
  }

  stop(): void {
    if (this.intervalId !== null) {
      clearInterval(this.intervalId);
      this.intervalId = null;
    }
    this.onPosition = null;
    this.onError = null;
  }

  async permissionStatus(): Promise<PermissionStatus> {
    return this.permissionState;
  }

  /**
   * Manually emit a position update.
   * Call this from tests to simulate user movement.
   */
  emitPosition(position: Position): void {
    this.lastPosition = position;
    if (this.onPosition) {
      this.onPosition(position);
    }
  }

  /**
   * Manually emit an error.
   * Call this from tests to simulate GPS errors.
   */
  emitError(error: PositionError): void {
    if (this.onError) {
      this.onError(error);
    }
  }

  /**
   * Set the permission state for testing.
   */
  setPermissionState(state: PermissionStatus): void {
    this.permissionState = state;
  }
}
