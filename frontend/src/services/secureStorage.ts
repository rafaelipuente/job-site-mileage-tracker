/**
 * Secure storage service for sensitive data like tokens.
 *
 * On native iOS: Uses iOS Keychain via capacitor-secure-storage-plugin
 * On web: Falls back to sessionStorage (NOT localStorage for security)
 *
 * IMPORTANT: Tokens are NEVER stored in localStorage in the native build.
 * The plugin uses iOS Keychain (kSecClassGenericPassword) which is encrypted
 * and protected by the device's secure enclave.
 */

import { Capacitor } from "@capacitor/core";
import { SecureStoragePlugin } from "capacitor-secure-storage-plugin";

// Static import on purpose: Capacitor plugin proxies expose a `then` property,
// so returning one from an async function makes the Promise wait forever.
function getSecureStoragePlugin() {
  return SecureStoragePlugin;
}

const KEYS = {
  ACCESS_TOKEN: "auth_access_token",
  REFRESH_TOKEN: "auth_refresh_token",
  TOKEN_EXPIRES_AT: "auth_token_expires_at",
} as const;

/**
 * Check if running in native context (iOS/Android)
 */
export function isNative(): boolean {
  return Capacitor.isNativePlatform();
}

/**
 * Store a value securely.
 * Native: iOS Keychain via capacitor-secure-storage-plugin
 * Web: sessionStorage
 */
async function setSecure(key: string, value: string): Promise<void> {
  if (isNative()) {
    const plugin = getSecureStoragePlugin();
    await plugin.set({ key, value });
  } else {
    sessionStorage.setItem(key, value);
  }
}

/**
 * Retrieve a value from secure storage.
 */
async function getSecure(key: string): Promise<string | null> {
  if (isNative()) {
    const plugin = getSecureStoragePlugin();
    try {
      const result = await plugin.get({ key });
      return result.value;
    } catch {
      return null;
    }
  } else {
    return sessionStorage.getItem(key);
  }
}

/**
 * Remove a value from secure storage.
 */
async function removeSecure(key: string): Promise<void> {
  if (isNative()) {
    const plugin = getSecureStoragePlugin();
    try {
      await plugin.remove({ key });
    } catch {
      // Key may not exist, ignore
    }
  } else {
    sessionStorage.removeItem(key);
  }
}

/**
 * Token storage interface
 */
export interface AuthTokens {
  accessToken: string;
  refreshToken?: string;
  expiresAt?: Date;
}

/**
 * Store authentication tokens securely.
 */
export async function storeTokens(tokens: AuthTokens): Promise<void> {
  await setSecure(KEYS.ACCESS_TOKEN, tokens.accessToken);

  if (tokens.refreshToken) {
    await setSecure(KEYS.REFRESH_TOKEN, tokens.refreshToken);
  }

  if (tokens.expiresAt) {
    await setSecure(KEYS.TOKEN_EXPIRES_AT, tokens.expiresAt.toISOString());
  }
}

/**
 * Retrieve stored authentication tokens.
 */
export async function getTokens(): Promise<AuthTokens | null> {
  const accessToken = await getSecure(KEYS.ACCESS_TOKEN);

  if (!accessToken) {
    return null;
  }

  const refreshToken = await getSecure(KEYS.REFRESH_TOKEN);
  const expiresAtStr = await getSecure(KEYS.TOKEN_EXPIRES_AT);

  return {
    accessToken,
    refreshToken: refreshToken ?? undefined,
    expiresAt: expiresAtStr ? new Date(expiresAtStr) : undefined,
  };
}

/**
 * Clear all stored tokens.
 */
export async function clearTokens(): Promise<void> {
  await removeSecure(KEYS.ACCESS_TOKEN);
  await removeSecure(KEYS.REFRESH_TOKEN);
  await removeSecure(KEYS.TOKEN_EXPIRES_AT);
}

/**
 * Check if tokens are expired.
 */
export async function isTokenExpired(): Promise<boolean> {
  const tokens = await getTokens();

  if (!tokens) {
    return true;
  }

  if (!tokens.expiresAt) {
    return false;
  }

  const bufferMs = 60 * 1000; // Refresh 1 minute before expiry
  return tokens.expiresAt.getTime() - bufferMs < Date.now();
}

/**
 * Get the access token if valid, null otherwise.
 */
export async function getValidAccessToken(): Promise<string | null> {
  if (await isTokenExpired()) {
    return null;
  }

  const tokens = await getTokens();
  return tokens?.accessToken ?? null;
}
