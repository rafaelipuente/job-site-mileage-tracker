import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { deleteAccount } from "../api/auth";
import { ApiError } from "../api/client";

export function SettingsPage() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState("");

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  const handleDeleteAccount = async () => {
    setDeleting(true);
    setError("");

    try {
      await deleteAccount();
      navigate("/login");
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Failed to delete account. Please try again.");
      }
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div 
      className="p-4"
      style={{ paddingBottom: 'calc(100px + env(safe-area-inset-bottom, 0px))' }}
    >
      <h1 className="text-2xl font-bold mb-6" style={{ color: 'var(--text-primary)' }}>Settings</h1>

      <div className="space-y-4">
        {/* Account Section */}
        <section className="glass-card overflow-hidden">
          <div className="px-4 py-3" style={{ borderBottom: '1px solid var(--glass-border)' }}>
            <h2 className="text-xs font-semibold uppercase tracking-wider" style={{ color: 'var(--text-tertiary)' }}>
              Account
            </h2>
          </div>
          <div className="px-4 py-3" style={{ borderBottom: '1px solid var(--glass-border)' }}>
            <div className="flex justify-between items-center">
              <span className="text-sm" style={{ color: 'var(--text-secondary)' }}>Email</span>
              <span className="text-sm" style={{ color: 'var(--text-primary)' }}>{user?.email}</span>
            </div>
          </div>
          <div className="px-4 py-3">
            <div className="flex justify-between items-center">
              <span className="text-sm" style={{ color: 'var(--text-secondary)' }}>Name</span>
              <span className="text-sm" style={{ color: 'var(--text-primary)' }}>{user?.name}</span>
            </div>
          </div>
        </section>

        {/* Sign Out Section */}
        <section className="glass-card overflow-hidden">
          <button
            onClick={handleLogout}
            className="w-full px-4 py-3 text-left text-base font-medium"
            style={{ color: 'var(--accent-primary)' }}
          >
            Sign Out
          </button>
        </section>

        {/* Danger Zone */}
        <section className="glass-card overflow-hidden">
          <div className="px-4 py-3" style={{ borderBottom: '1px solid var(--glass-border)' }}>
            <h2 className="text-xs font-semibold uppercase tracking-wider" style={{ color: 'var(--text-tertiary)' }}>
              Danger Zone
            </h2>
          </div>
          <button
            onClick={() => setShowDeleteConfirm(true)}
            className="w-full px-4 py-3 text-left text-base font-medium"
            style={{ color: 'var(--accent-danger)' }}
          >
            Delete Account
          </button>
        </section>

        <p className="text-xs px-4 text-center" style={{ color: 'var(--text-tertiary)' }}>
          Deleting your account will permanently remove all your data including workdays, stops, and mileage records. This action cannot be undone.
        </p>
      </div>

      {/* Delete Confirmation Sheet */}
      {showDeleteConfirm && (
        <div
          className="action-sheet-overlay visible"
          onClick={() => !deleting && setShowDeleteConfirm(false)}
        >
          <div 
            className="action-sheet visible"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="action-sheet-content p-6">
              <h2 className="text-xl font-bold mb-2 text-center" style={{ color: 'var(--text-primary)' }}>
                Delete Account?
              </h2>
              <p className="text-sm mb-6 text-center" style={{ color: 'var(--text-secondary)' }}>
                This will permanently delete your account and all associated data. This action cannot be undone.
              </p>

              {error && (
                <div className="glass-card px-4 py-3 text-sm mb-4" style={{ 
                  background: 'rgba(255, 69, 58, 0.1)',
                  borderColor: 'rgba(255, 69, 58, 0.3)',
                  color: 'var(--accent-danger)'
                }}>
                  {error}
                </div>
              )}

              <div className="space-y-3">
                <button
                  onClick={handleDeleteAccount}
                  disabled={deleting}
                  className="btn btn-danger w-full"
                >
                  {deleting ? "Deleting..." : "Delete My Account"}
                </button>
                <button
                  onClick={() => setShowDeleteConfirm(false)}
                  disabled={deleting}
                  className="btn btn-secondary w-full"
                >
                  Cancel
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
