import {
  createContext,
  useContext,
  useState,
  useEffect,
  type ReactNode,
} from "react";
import { hasAccessToken } from "../api/client";
import { getMe, login as apiLogin, signup as apiSignup, logout as apiLogout, signInWithApple as apiSignInWithApple, type User } from "../api/auth";

interface AuthContextType {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  signup: (email: string, password: string, name: string) => Promise<void>;
  signInWithApple: (identityToken: string, userName?: string | null) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      // Restore an existing session (getMe uses Keychain on native, localStorage on web).
      if (await hasAccessToken()) {
        try {
          const me = await getMe();
          if (!cancelled) setUser(me);
          return;
        } catch {
          localStorage.removeItem("access_token");
        }
      }
      // Local-testing only: auto sign in to a dev account when explicitly enabled
      // via frontend/.env.local (gitignored). Never set these for release builds.
      const devEmail = import.meta.env.VITE_DEV_AUTO_LOGIN_EMAIL as string | undefined;
      const devPassword = import.meta.env.VITE_DEV_AUTO_LOGIN_PASSWORD as string | undefined;
      if (import.meta.env.VITE_DEV_AUTO_LOGIN === "true" && devEmail && devPassword) {
        try {
          try {
            await apiLogin(devEmail, devPassword);
          } catch {
            await apiSignup(devEmail, devPassword, "Dev Tester");
          }
          const me = await getMe();
          if (!cancelled) setUser(me);
        } catch (err) {
          console.warn("Dev auto-login failed", err);
        }
      }
    })().finally(() => {
      if (!cancelled) setLoading(false);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  const login = async (email: string, password: string) => {
    await apiLogin(email, password);
    const userData = await getMe();
    setUser(userData);
  };

  const signup = async (email: string, password: string, name: string) => {
    await apiSignup(email, password, name);
    const userData = await getMe();
    setUser(userData);
  };

  const signInWithApple = async (identityToken: string, userName?: string | null) => {
    await apiSignInWithApple(identityToken, userName);
    const userData = await getMe();
    setUser(userData);
  };

  const logout = async () => {
    await apiLogout();
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, signup, signInWithApple, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
