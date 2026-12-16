/**
 * @mileage-tracker/core
 * 
 * Core TypeScript SDK for embedding mileage tracking in your application.
 */

export { MileageTracker } from './tracker';
export { MileageTrackerApi } from './api';
export { BrowserPositionProvider, MockPositionProvider } from './providers';
export type { MockPositionProviderOptions } from './providers/mock';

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
} from './types';

export { MileageTrackerError } from './types';
