import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { ApiError } from "../api/client";
import { isAppleSignInAvailable, signInWithApple as performAppleSignIn } from "../services/appleAuth";

export function LoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [appleLoading, setAppleLoading] = useState(false);
  const { login, signInWithApple } = useAuth();
  const navigate = useNavigate();
  const showAppleSignIn = isAppleSignInAvailable();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);

    try {
      await login(email, password);
      navigate("/");
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Something went wrong. Please try again.");
      }
    } finally {
      setLoading(false);
    }
  };

  const handleAppleSignIn = async () => {
    setError("");
    setAppleLoading(true);

    try {
      const result = await performAppleSignIn();
      await signInWithApple(result.identityToken, result.fullName);
      navigate("/");
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else if (err instanceof Error) {
        if (err.message.includes("canceled") || err.message.includes("cancelled")) {
          return;
        }
        setError(err.message);
      } else {
        setError("Apple sign in failed. Please try again.");
      }
    } finally {
      setAppleLoading(false);
    }
  };

  return (
    <div 
      className="min-h-screen flex flex-col justify-center px-6 py-12"
      style={{ paddingTop: 'max(48px, env(safe-area-inset-top))' }}
    >
      <div className="mx-auto w-full max-w-sm">
        {/* Logo/Title area with iridescent accent */}
        <div className="text-center mb-10">
          <div className="inline-flex items-center justify-center w-16 h-16 rounded-full glass-card iridescent-glow mb-4">
            <svg className="w-8 h-8" style={{ color: 'var(--iridescent-cyan)' }} fill="currentColor" viewBox="0 0 24 24">
              <path d="M12 2C8.13 2 5 5.13 5 9c0 5.25 7 13 7 13s7-7.75 7-13c0-3.87-3.13-7-7-7zm0 9.5c-1.38 0-2.5-1.12-2.5-2.5s1.12-2.5 2.5-2.5 2.5 1.12 2.5 2.5-1.12 2.5-2.5 2.5z"/>
            </svg>
          </div>
          <h1 className="text-3xl font-bold tracking-tight" style={{ color: 'var(--text-primary)' }}>
            Mileage Tracker
          </h1>
          <p className="mt-2" style={{ color: 'var(--text-secondary)' }}>
            Log your job site stops
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {error && (
            <div className="glass-card px-4 py-3 text-sm" style={{ 
              background: 'rgba(255, 69, 58, 0.1)',
              borderColor: 'rgba(255, 69, 58, 0.3)',
              color: 'var(--accent-danger)'
            }}>
              {error}
            </div>
          )}

          <div>
            <label htmlFor="email" className="block text-sm mb-2 font-medium" style={{ color: 'var(--text-secondary)' }}>
              Email
            </label>
            <input
              id="email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              autoComplete="email"
              className="w-full"
              placeholder="you@example.com"
            />
          </div>

          <div>
            <label htmlFor="password" className="block text-sm mb-2 font-medium" style={{ color: 'var(--text-secondary)' }}>
              Password
            </label>
            <input
              id="password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              autoComplete="current-password"
              className="w-full"
              placeholder="••••••••"
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="btn btn-primary w-full mt-6"
          >
            {loading ? "Signing in..." : "Sign In"}
          </button>
        </form>

        {showAppleSignIn && (
          <>
            <div className="flex items-center my-6">
              <div className="flex-1 h-px" style={{ background: 'var(--glass-border)' }} />
              <span className="px-4 text-sm" style={{ color: 'var(--text-tertiary)' }}>or</span>
              <div className="flex-1 h-px" style={{ background: 'var(--glass-border)' }} />
            </div>

            <button
              onClick={handleAppleSignIn}
              disabled={appleLoading}
              className="btn btn-apple w-full"
            >
              <svg className="w-5 h-5" viewBox="0 0 24 24" fill="currentColor">
                <path d="M17.05 20.28c-.98.95-2.05.8-3.08.35-1.09-.46-2.09-.48-3.24 0-1.44.62-2.2.44-3.06-.35C2.79 15.25 3.51 7.59 9.05 7.31c1.35.07 2.29.74 3.08.8 1.18-.24 2.31-.93 3.57-.84 1.51.12 2.65.72 3.4 1.8-3.12 1.87-2.38 5.98.48 7.13-.57 1.5-1.31 2.99-2.53 4.08zM12.03 7.25c-.15-2.23 1.66-4.07 3.74-4.25.29 2.58-2.34 4.5-3.74 4.25z"/>
              </svg>
              {appleLoading ? "Signing in..." : "Sign in with Apple"}
            </button>
          </>
        )}

        <p className="mt-10 text-center text-sm" style={{ color: 'var(--text-secondary)' }}>
          Don't have an account?{" "}
          <Link to="/signup" style={{ color: 'var(--accent-primary)' }} className="font-medium">
            Sign up
          </Link>
        </p>
      </div>
    </div>
  );
}
