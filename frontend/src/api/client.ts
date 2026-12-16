import { Capacitor } from "@capacitor/core";
import { getValidAccessToken, storeTokens, clearTokens } from "../services/secureStorage";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:5555";

interface FetchOptions extends RequestInit {
  requireAuth?: boolean;
  redirectOn401?: boolean;
}

export class ApiError extends Error {
  public status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

/**
 * Get the stored access token.
 * Native: Uses secure storage (iOS Keychain)
 * Web: Uses localStorage for backward compatibility
 */
async function getAccessToken(): Promise<string | null> {
  if (Capacitor.isNativePlatform()) {
    return getValidAccessToken();
  }
  return localStorage.getItem("access_token");
}

/** Whether a session token is stored (Keychain on native, localStorage on web). */
export async function hasAccessToken(): Promise<boolean> {
  return Boolean(await getAccessToken());
}

/**
 * Store an access token.
 * Native: Uses secure storage (iOS Keychain)
 * Web: Uses localStorage for backward compatibility
 */
async function setAccessToken(token: string): Promise<void> {
  if (Capacitor.isNativePlatform()) {
    await storeTokens({ accessToken: token });
  } else {
    localStorage.setItem("access_token", token);
  }
}

/**
 * Clear the access token.
 */
async function removeAccessToken(): Promise<void> {
  if (Capacitor.isNativePlatform()) {
    await clearTokens();
  } else {
    localStorage.removeItem("access_token");
  }
}

export async function apiFetch<T>(
  endpoint: string,
  options: FetchOptions = {}
): Promise<T> {
  const { requireAuth = true, redirectOn401 = true, ...fetchOptions } = options;

  const headers: HeadersInit = {
    "Content-Type": "application/json",
    ...(fetchOptions.headers || {}),
  };

  if (requireAuth) {
    const token = await getAccessToken();
    if (token) {
      (headers as Record<string, string>)["Authorization"] = `Bearer ${token}`;
    }
  }

  const response = await fetch(`${API_URL}/v1${endpoint}`, {
    ...fetchOptions,
    headers,
    credentials: "include",
  });

  if (response.status === 401 && requireAuth) {
    const refreshed = await refreshToken();
    if (refreshed) {
      const newToken = await getAccessToken();
      (headers as Record<string, string>)["Authorization"] =
        `Bearer ${newToken}`;
      const retryResponse = await fetch(`${API_URL}/v1${endpoint}`, {
        ...fetchOptions,
        headers,
        credentials: "include",
      });
      if (!retryResponse.ok) {
        const data = await retryResponse.json().catch(() => ({}));
        throw new ApiError(
          retryResponse.status,
          data.detail || "Request failed"
        );
      }
      if (retryResponse.status === 204) return null as T;
      return retryResponse.json();
    }
    await removeAccessToken();
    if (redirectOn401) {
      window.location.href = "/login";
    }
    throw new ApiError(401, "Session expired");
  }

  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new ApiError(response.status, data.detail || "Request failed");
  }

  if (response.status === 204) return null as T;
  const text = await response.text();
  if (!text) return null as T;
  return JSON.parse(text);
}

async function refreshToken(): Promise<boolean> {
  try {
    const response = await fetch(`${API_URL}/v1/auth/refresh`, {
      method: "POST",
      credentials: "include",
    });
    if (!response.ok) return false;
    const data = await response.json();
    await setAccessToken(data.access_token);
    return true;
  } catch {
    return false;
  }
}

/**
 * Save access token after login.
 * This should be called after successful authentication.
 */
export async function saveAccessToken(token: string): Promise<void> {
  await setAccessToken(token);
}
