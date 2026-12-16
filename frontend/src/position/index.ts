export type { Position, PositionError, PermissionStatus, PositionProvider } from "./types";
export { BrowserPositionProvider } from "./BrowserPositionProvider";

// CapacitorPositionProvider for native iOS/Android with foreground support
export { CapacitorPositionProvider, type CapacitorPositionProviderOptions } from "./CapacitorPositionProvider";

// BackgroundPositionProvider for REAL background tracking on iOS with buffering
export { BackgroundPositionProvider, type BackgroundPositionProviderOptions } from "./BackgroundPositionProvider";

// MockPositionProvider is exported but should ONLY be used in tests
export { MockPositionProvider, type MockPositionProviderOptions } from "./MockPositionProvider";
