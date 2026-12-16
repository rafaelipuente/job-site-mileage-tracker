/**
 * @mileage-tracker/react
 * 
 * React components for embedding mileage tracking in your application.
 */

export { MileageTrackerProvider, useMileageTracker, type MileageTrackerProviderProps } from './context';
export { StartStopButton, SaveLocationButton, AddressTrail } from './components';
export type { StartStopButtonProps, SaveLocationButtonProps, AddressTrailProps } from './components';

// Re-export types from core for convenience
export type {
  Position,
  PositionError,
  PermissionStatus,
  PositionProvider,
  SavedLocation,
  PassedAddress,
  Workday,
  Stop,
  Leg,
  MileageTrackerConfig,
  TrackingStatus,
  SpeedStatus,
  TrackerEvents,
  ApiErrorCode,
} from '@mileage-tracker/core';

export { MileageTrackerError, MileageTracker, BrowserPositionProvider, MockPositionProvider } from '@mileage-tracker/core';
