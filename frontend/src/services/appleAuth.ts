/**
 * Sign in with Apple service for native iOS apps.
 * 
 * Uses @capacitor-community/apple-sign-in plugin.
 */

import { registerPlugin } from "@capacitor/core";
import { Capacitor } from "@capacitor/core";

interface SignInWithApplePlugin {
  authorize(options?: {
    clientId?: string;
    redirectURI?: string;
    scopes?: string;
    state?: string;
    nonce?: string;
  }): Promise<{
    response: {
      user: string;
      email: string | null;
      givenName: string | null;
      familyName: string | null;
      identityToken: string;
      authorizationCode: string;
    };
  }>;
}

const SignInWithApple = registerPlugin<SignInWithApplePlugin>("SignInWithApple");

export interface AppleSignInResult {
  identityToken: string;
  user: string;
  email: string | null;
  fullName: string | null;
}

/**
 * Check if Sign in with Apple is available (only on native iOS).
 */
export function isAppleSignInAvailable(): boolean {
  return Capacitor.isNativePlatform() && Capacitor.getPlatform() === "ios";
}

/**
 * Perform Sign in with Apple on iOS.
 * 
 * @returns The Apple identity token and user info
 * @throws Error if sign-in fails or is cancelled
 */
export async function signInWithApple(): Promise<AppleSignInResult> {
  if (!isAppleSignInAvailable()) {
    throw new Error("Sign in with Apple is only available on iOS");
  }
  
  const result = await SignInWithApple.authorize({
    scopes: "email name",
  });
  
  const { user, email, givenName, familyName, identityToken } = result.response;
  
  let fullName: string | null = null;
  if (givenName || familyName) {
    fullName = [givenName, familyName].filter(Boolean).join(" ");
  }
  
  return {
    identityToken,
    user,
    email,
    fullName,
  };
}
