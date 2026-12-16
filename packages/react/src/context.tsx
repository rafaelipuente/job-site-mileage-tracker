/**
 * React context and provider for the mileage tracker.
 */

import {
  createContext,
  useContext,
  useEffect,
  useState,
  useCallback,
  useRef,
  type ReactNode,
} from 'react';
import {
  MileageTracker,
  type MileageTrackerConfig,
  type TrackingStatus,
  type SpeedStatus,
  type Position,
  type SavedLocation,
  type PositionProvider,
} from '@mileage-tracker/core';

interface MileageTrackerContextValue {
  tracker: MileageTracker | null;
  status: TrackingStatus;
  speedStatus: SpeedStatus;
  lastPosition: Position | null;
  isReady: boolean;
  error: Error | null;
  startTracking: () => Promise<void>;
  stopTracking: () => Promise<void>;
  saveLocation: () => Promise<SavedLocation>;
}

const MileageTrackerContext = createContext<MileageTrackerContextValue | null>(null);

export interface MileageTrackerProviderProps {
  children: ReactNode;
  publishableKey: string;
  getToken: () => Promise<string>;
  onTokenExpired?: () => Promise<string>;
  baseUrl?: string;
  positionProvider?: PositionProvider;
  uploadInterval?: number;
  onError?: (error: Error) => void;
  onLocationSaved?: (location: SavedLocation) => void;
  onDwellDetected?: (location: SavedLocation) => void;
}

export function MileageTrackerProvider({
  children,
  publishableKey,
  getToken,
  onTokenExpired,
  baseUrl,
  positionProvider,
  uploadInterval,
  onError,
  onLocationSaved,
  onDwellDetected,
}: MileageTrackerProviderProps) {
  const [tracker, setTracker] = useState<MileageTracker | null>(null);
  const [status, setStatus] = useState<TrackingStatus>('idle');
  const [speedStatus, setSpeedStatus] = useState<SpeedStatus>({
    isMoving: false,
    speedMph: null,
    canSave: true,
  });
  const [lastPosition, setLastPosition] = useState<Position | null>(null);
  const [isReady, setIsReady] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const onErrorRef = useRef(onError);
  const onLocationSavedRef = useRef(onLocationSaved);
  const onDwellDetectedRef = useRef(onDwellDetected);

  useEffect(() => {
    onErrorRef.current = onError;
    onLocationSavedRef.current = onLocationSaved;
    onDwellDetectedRef.current = onDwellDetected;
  }, [onError, onLocationSaved, onDwellDetected]);

  useEffect(() => {
    const config: MileageTrackerConfig = {
      publishableKey,
      getToken,
      onTokenExpired,
      baseUrl,
      positionProvider,
      uploadInterval,
    };

    const instance = new MileageTracker(config);
    setTracker(instance);
    setIsReady(true);

    const unsubStatus = instance.on('statusChange', setStatus);
    const unsubSpeed = instance.on('speedChange', setSpeedStatus);
    const unsubPosition = instance.on('position', setLastPosition);
    const unsubError = instance.on('error', (err) => {
      setError(new Error(err.message));
      onErrorRef.current?.(new Error(err.message));
    });
    const unsubLocationSaved = instance.on('locationSaved', (loc) => {
      onLocationSavedRef.current?.(loc);
    });
    const unsubDwellDetected = instance.on('dwellDetected', (loc) => {
      onDwellDetectedRef.current?.(loc);
    });

    return () => {
      unsubStatus();
      unsubSpeed();
      unsubPosition();
      unsubError();
      unsubLocationSaved();
      unsubDwellDetected();
      instance.destroy();
    };
  }, [publishableKey, getToken, onTokenExpired, baseUrl, positionProvider, uploadInterval]);

  const startTracking = useCallback(async () => {
    if (!tracker) throw new Error('Tracker not initialized');
    setError(null);
    try {
      await tracker.startTracking();
    } catch (err) {
      setError(err instanceof Error ? err : new Error(String(err)));
      throw err;
    }
  }, [tracker]);

  const stopTracking = useCallback(async () => {
    if (!tracker) throw new Error('Tracker not initialized');
    setError(null);
    try {
      await tracker.stopTracking();
    } catch (err) {
      setError(err instanceof Error ? err : new Error(String(err)));
      throw err;
    }
  }, [tracker]);

  const saveLocation = useCallback(async () => {
    if (!tracker) throw new Error('Tracker not initialized');
    setError(null);
    try {
      return await tracker.saveLocation();
    } catch (err) {
      setError(err instanceof Error ? err : new Error(String(err)));
      throw err;
    }
  }, [tracker]);

  const value: MileageTrackerContextValue = {
    tracker,
    status,
    speedStatus,
    lastPosition,
    isReady,
    error,
    startTracking,
    stopTracking,
    saveLocation,
  };

  return (
    <MileageTrackerContext.Provider value={value}>
      {children}
    </MileageTrackerContext.Provider>
  );
}

export function useMileageTracker(): MileageTrackerContextValue {
  const context = useContext(MileageTrackerContext);
  if (!context) {
    throw new Error('useMileageTracker must be used within a MileageTrackerProvider');
  }
  return context;
}
