import { useState, useCallback, useRef } from "react";
import type { PointerEvent as ReactPointerEvent } from "react";
import { createPortal } from "react-dom";

interface StartStopButtonProps {
  isActive: boolean;
  onStart: () => Promise<void>;
  onStop: () => Promise<void>;
  disabled?: boolean;
}

export function StartStopButton({
  isActive,
  onStart,
  onStop,
  disabled = false,
}: StartStopButtonProps) {
  const [pressing, setPressing] = useState(false);
  const [loading, setLoading] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [ripples, setRipples] = useState<{ id: number; x: number; y: number }[]>([]);
  const btnRef = useRef<HTMLButtonElement>(null);
  const rippleId = useRef(0);

  // Move the glass highlight toward the finger/cursor.
  const trackPointer = (e: ReactPointerEvent<HTMLButtonElement>) => {
    const el = btnRef.current;
    if (!el) return;
    const r = el.getBoundingClientRect();
    el.style.setProperty("--mx", `${((e.clientX - r.left) / r.width) * 100}%`);
    el.style.setProperty("--my", `${((e.clientY - r.top) / r.height) * 100}%`);
  };

  const resetPointer = () => {
    btnRef.current?.style.setProperty("--mx", "35%");
    btnRef.current?.style.setProperty("--my", "28%");
  };

  const addRipple = (e: ReactPointerEvent<HTMLButtonElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    const id = ++rippleId.current;
    setRipples((rs) => [...rs, { id, x: e.clientX - r.left, y: e.clientY - r.top }]);
    window.setTimeout(() => setRipples((rs) => rs.filter((x) => x.id !== id)), 700);
  };

  const triggerHaptic = useCallback((style: 'light' | 'medium' | 'heavy' = 'medium') => {
    if ("vibrate" in navigator) {
      const durations = { light: 10, medium: 25, heavy: 50 };
      navigator.vibrate(durations[style]);
    }
  }, []);

  const handleClick = async () => {
    if (disabled || loading) return;
    triggerHaptic('medium');

    if (isActive) {
      setShowConfirm(true);
    } else {
      setLoading(true);
      try {
        await onStart();
      } finally {
        setLoading(false);
      }
    }
  };

  const handleConfirmStop = async () => {
    triggerHaptic('heavy');
    setShowConfirm(false);
    setLoading(true);
    try {
      await onStop();
    } finally {
      setLoading(false);
    }
  };

  const handleCancelStop = () => {
    triggerHaptic('light');
    setShowConfirm(false);
  };

  const buttonSize = "65vw";
  const maxSize = "280px";

  return (
    <>
      <div className="relative flex items-center justify-center">
        {isActive && <OrbPulseRing />}
        <span
          className={`orb-halo ${isActive ? "active" : ""} ${pressing && !disabled ? "pressing" : ""}`}
          style={{ width: `min(${buttonSize}, ${maxSize})`, height: `min(${buttonSize}, ${maxSize})` }}
          aria-hidden
        />
        <button
          ref={btnRef}
          onClick={handleClick}
          onPointerDown={(e) => {
            setPressing(true);
            trackPointer(e);
            if (!disabled && !loading) addRipple(e);
          }}
          onPointerMove={trackPointer}
          onPointerUp={() => setPressing(false)}
          onPointerLeave={() => {
            setPressing(false);
            resetPointer();
          }}
          disabled={disabled || loading}
          aria-label={isActive ? "Stop tracking" : "Start tracking"}
          className={`orb-button uppercase flex items-center justify-center ${isActive ? "active" : ""} ${pressing && !disabled ? "pressing" : ""}`}
          style={{
            width: `min(${buttonSize}, ${maxSize})`,
            height: `min(${buttonSize}, ${maxSize})`,
            fontSize: "clamp(1.6rem, 6.5vw, 2rem)",
          }}
        >
          <span className="orb-rim" aria-hidden />
          <span className="orb-gloss" aria-hidden />
          {ripples.map((r) => (
            <span key={r.id} className="orb-ripple" style={{ left: r.x, top: r.y }} aria-hidden />
          ))}
          <span className="orb-label">
            {loading ? <LoadingDots /> : isActive ? "Stop" : "Start"}
          </span>
        </button>
      </div>

      {showConfirm && (
        <ActionSheet
          title="End Tracking"
          message="Are you sure you want to stop tracking? Your current location will be saved."
          actions={[
            {
              label: "End Tracking",
              destructive: true,
              onClick: handleConfirmStop,
            },
          ]}
          onCancel={handleCancelStop}
        />
      )}
    </>
  );
}

function OrbPulseRing() {
  return (
    <div
      className="absolute rounded-full pointer-events-none"
      style={{
        width: "min(75vw, 320px)",
        height: "min(75vw, 320px)",
        background: 'var(--iridescent-gradient)',
        opacity: 0.3,
        animation: "orb-pulse-ring 2.5s cubic-bezier(0.4, 0, 0.6, 1) infinite",
      }}
    />
  );
}

function LoadingDots() {
  return (
    <span className="flex items-center justify-center gap-1.5">
      {[0, 1, 2].map((i) => (
        <span
          key={i}
          className="w-2.5 h-2.5 rounded-full"
          style={{
            background: 'var(--text-primary)',
            opacity: 0.6,
            animation: `bounce 1s infinite`,
            animationDelay: `${i * 0.15}s`,
          }}
        />
      ))}
    </span>
  );
}

interface ActionSheetAction {
  label: string;
  destructive?: boolean;
  onClick: () => void;
}

interface ActionSheetProps {
  title?: string;
  message?: string;
  actions: ActionSheetAction[];
  onCancel: () => void;
}

function ActionSheet({ title, message, actions, onCancel }: ActionSheetProps) {
  return createPortal(
    <div className="action-sheet-overlay visible" onClick={onCancel}>
      <div className="action-sheet visible" onClick={(e) => e.stopPropagation()}>
        <div className="action-sheet-content">
          {title && <div className="action-sheet-title">{title}</div>}
          {message && <div className="action-sheet-message">{message}</div>}
          {actions.map((action, i) => (
            <button
              key={i}
              className={`action-sheet-button ${action.destructive ? 'destructive' : ''}`}
              onClick={action.onClick}
              type="button"
            >
              {action.label}
            </button>
          ))}
        </div>
        <div className="action-sheet-cancel">
          <button
            className="action-sheet-button"
            onClick={onCancel}
            type="button"
          >
            Cancel
          </button>
        </div>
      </div>
    </div>,
    document.body
  );
}
