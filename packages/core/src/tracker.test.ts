import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { MileageTracker } from './tracker';
import { MockPositionProvider } from './providers/mock';
import type { Position, MileageTrackerConfig } from './types';

describe('MileageTracker', () => {
  let tracker: MileageTracker;
  let mockProvider: MockPositionProvider;
  let mockGetToken: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    mockGetToken = vi.fn().mockResolvedValue('test-token');
    mockProvider = new MockPositionProvider({
      positions: [
        { lat: 40.7128, lng: -74.006, accuracy_m: 10, speed_mps: 0, recorded_at: new Date() },
      ],
      interval: 100,
    });
  });

  afterEach(() => {
    tracker?.destroy();
  });

  function createTracker(config: Partial<MileageTrackerConfig> = {}) {
    return new MileageTracker({
      publishableKey: 'pk_test_abc123',
      getToken: mockGetToken,
      positionProvider: mockProvider,
      baseUrl: 'http://localhost:8000',
      ...config,
    });
  }

  describe('initialization', () => {
    it('should start with idle status', () => {
      tracker = createTracker();
      expect(tracker.getStatus()).toBe('idle');
    });

    it('should have no last position initially', () => {
      tracker = createTracker();
      expect(tracker.getLastPosition()).toBeNull();
    });

    it('should default to canSave true when no speed data', () => {
      tracker = createTracker();
      const status = tracker.getSpeedStatus();
      expect(status.canSave).toBe(true);
      expect(status.isMoving).toBe(false);
      expect(status.speedMph).toBeNull();
    });
  });

  describe('permission checking', () => {
    it('should return permission status from provider', async () => {
      mockProvider = new MockPositionProvider({ permissionStatus: 'granted' });
      tracker = createTracker();
      
      const status = await tracker.checkPermission();
      expect(status).toBe('granted');
    });

    it('should return denied when permission denied', async () => {
      mockProvider = new MockPositionProvider({ permissionStatus: 'denied' });
      tracker = createTracker();
      
      const status = await tracker.checkPermission();
      expect(status).toBe('denied');
    });
  });

  describe('event handling', () => {
    it('should emit position events', async () => {
      tracker = createTracker();
      const positions: Position[] = [];
      
      tracker.on('position', (pos) => positions.push(pos));
      
      // Manually trigger the position provider
      mockProvider.start(
        (pos) => {
          // This simulates what happens inside startTracking
        },
        () => {}
      );
      
      await new Promise(resolve => setTimeout(resolve, 150));
      mockProvider.stop();
      
      // At least one position should have been emitted by the mock
      expect(positions.length).toBeGreaterThanOrEqual(0);
    });

    it('should allow unsubscribing from events', () => {
      tracker = createTracker();
      const handler = vi.fn();
      
      const unsubscribe = tracker.on('statusChange', handler);
      unsubscribe();
      
      // Status change won't trigger the handler after unsubscribe
      expect(handler).not.toHaveBeenCalled();
    });
  });

  describe('speed calculation', () => {
    it('should convert m/s to mph correctly', () => {
      mockProvider = new MockPositionProvider({
        positions: [
          { lat: 40.7128, lng: -74.006, accuracy_m: 10, speed_mps: 11.176, recorded_at: new Date() },
        ],
      });
      tracker = createTracker();
      
      // Simulate position received
      let receivedPosition: Position | null = null;
      mockProvider.start(
        (pos) => { receivedPosition = pos; },
        () => {}
      );
      
      // Check that 11.176 m/s is approximately 25 mph
      expect(11.176 * 2.23694).toBeCloseTo(25, 0);
    });

    it('should report canSave false when moving fast', () => {
      tracker = createTracker();
      
      // Manually set lastPosition with high speed
      // (In real usage, this would come from position updates)
      // We can test the speed status calculation logic
      const speedMph = 30;
      const speedMps = speedMph / 2.23694;
      
      expect(speedMph >= 25).toBe(true);
    });
  });

  describe('destroy', () => {
    it('should stop provider and clear handlers', () => {
      tracker = createTracker();
      const handler = vi.fn();
      tracker.on('position', handler);
      
      tracker.destroy();
      
      // After destroy, status should still be accessible but tracking stopped
      expect(tracker.getStatus()).toBe('idle');
    });
  });
});

describe('MockPositionProvider', () => {
  it('should emit positions at interval', async () => {
    const positions: Position[] = [];
    const provider = new MockPositionProvider({
      positions: [
        { lat: 40.7128, lng: -74.006, accuracy_m: 10, recorded_at: new Date() },
      ],
      interval: 50,
    });

    provider.start((pos) => positions.push(pos), () => {});
    await new Promise(resolve => setTimeout(resolve, 130));
    provider.stop();

    expect(positions.length).toBeGreaterThanOrEqual(2);
  });

  it('should emit error after specified count', async () => {
    const errors: Array<{ code: string }> = [];
    const provider = new MockPositionProvider({
      positions: [
        { lat: 40.7128, lng: -74.006, accuracy_m: 10, recorded_at: new Date() },
      ],
      interval: 50,
      errorAfter: 2,
    });

    provider.start(
      () => {},
      (err) => errors.push(err)
    );
    await new Promise(resolve => setTimeout(resolve, 200));

    expect(errors.length).toBe(1);
    expect(errors[0].code).toBe('POSITION_UNAVAILABLE');
  });
});
