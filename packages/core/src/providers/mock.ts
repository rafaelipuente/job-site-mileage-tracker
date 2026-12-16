/**
 * Mock position provider for testing.
 */

import type { Position, PositionError, PermissionStatus, PositionProvider } from '../types';

export interface MockPositionProviderOptions {
  /** Initial positions to emit */
  positions?: Position[];
  /** Interval between position updates in ms */
  interval?: number;
  /** Permission status to return */
  permissionStatus?: PermissionStatus;
  /** Error to emit after N positions */
  errorAfter?: number;
  /** Error to emit */
  error?: PositionError;
}

/**
 * Mock position provider for testing without real GPS.
 */
export class MockPositionProvider implements PositionProvider {
  private intervalId: ReturnType<typeof setInterval> | null = null;
  private positionIndex = 0;
  private positions: Position[];
  private interval: number;
  private permission: PermissionStatus;
  private errorAfter?: number;
  private error?: PositionError;

  constructor(options: MockPositionProviderOptions = {}) {
    this.positions = options.positions ?? [
      {
        lat: 40.7128,
        lng: -74.006,
        accuracy_m: 10,
        speed_mps: 0,
        recorded_at: new Date(),
      },
    ];
    this.interval = options.interval ?? 1000;
    this.permission = options.permissionStatus ?? 'granted';
    this.errorAfter = options.errorAfter;
    this.error = options.error;
  }

  start(
    onPosition: (position: Position) => void,
    onError: (error: PositionError) => void
  ): void {
    if (this.intervalId !== null) {
      this.stop();
    }

    const emit = () => {
      if (this.errorAfter !== undefined && this.positionIndex >= this.errorAfter) {
        onError(
          this.error ?? {
            code: 'POSITION_UNAVAILABLE',
            message: 'Mock error triggered',
          }
        );
        this.stop();
        return;
      }

      const position = this.positions[this.positionIndex % this.positions.length];
      onPosition({
        ...position,
        recorded_at: new Date(),
      });
      this.positionIndex++;
    };

    emit();
    this.intervalId = setInterval(emit, this.interval);
  }

  stop(): void {
    if (this.intervalId !== null) {
      clearInterval(this.intervalId);
      this.intervalId = null;
    }
    this.positionIndex = 0;
  }

  async permissionStatus(): Promise<PermissionStatus> {
    return this.permission;
  }

  /** Add a position to the mock queue */
  addPosition(position: Position): void {
    this.positions.push(position);
  }

  /** Clear all positions */
  clearPositions(): void {
    this.positions = [];
    this.positionIndex = 0;
  }
}
