import { apiFetch, saveAccessToken } from "./client";
import { clearTokens, isNative } from "../services/secureStorage";

export interface User {
  id: string;
  email: string;
  name: string;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export async function signup(
  email: string,
  password: string,
  name: string
): Promise<TokenResponse> {
  const response = await apiFetch<TokenResponse>("/auth/signup", {
    method: "POST",
    body: JSON.stringify({ email, password, name }),
    requireAuth: false,
  });
  await saveAccessToken(response.access_token);
  return response;
}

export async function login(
  email: string,
  password: string
): Promise<TokenResponse> {
  const response = await apiFetch<TokenResponse>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
    requireAuth: false,
  });
  await saveAccessToken(response.access_token);
  return response;
}

export async function logout(): Promise<void> {
  await apiFetch("/auth/logout", { method: "POST" });
  if (isNative()) {
    await clearTokens();
  } else {
    localStorage.removeItem("access_token");
  }
}

export async function getMe(): Promise<User> {
  return apiFetch<User>("/auth/me");
}

export async function signInWithApple(
  identityToken: string,
  userName?: string | null
): Promise<TokenResponse> {
  const response = await apiFetch<TokenResponse>("/auth/apple", {
    method: "POST",
    body: JSON.stringify({
      identity_token: identityToken,
      user_name: userName,
    }),
    requireAuth: false,
  });
  await saveAccessToken(response.access_token);
  return response;
}

export async function deleteAccount(): Promise<{ message: string }> {
  const result = await apiFetch<{ message: string }>("/auth/me", {
    method: "DELETE",
  });
  
  if (isNative()) {
    await clearTokens();
  } else {
    localStorage.removeItem("access_token");
  }
  
  return result;
}
