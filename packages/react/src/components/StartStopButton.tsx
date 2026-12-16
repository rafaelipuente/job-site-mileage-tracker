/**
 * Start/Stop tracking button with confirmation modal.
 */

import { useState, useCallback, type ReactNode, type CSSProperties } from 'react';
import { useMileageTracker } from '../context';

export interface StartStopButtonProps {
  /** Custom render function for the button */
  children?: (props: {
    status: 'idle' | 'starting' | 'tracking' | 'stopping' | 'error';
    isTracking: boolean;
    onClick: () => void;
  }) => ReactNode;
  /** Called when tracking starts successfully */
  onStart?: () => void;
  /** Called when tracking stops successfully */
  onStop?: () => void;
  /** Called when an error occurs */
  onError?: (error: Error) => void;
  /** Whether to show confirmation modal before stopping */
  confirmStop?: boolean;
  /** Custom confirmation message */
  confirmMessage?: string;
  /** Additional class name */
  className?: string;
  /** Additional inline styles */
  style?: CSSProperties;
  /** Disabled state */
  disabled?: boolean;
}

const defaultStyles: Record<string, CSSProperties> = {
  button: {
    padding: '16px 32px',
    fontSize: '18px',
    fontWeight: 600,
    borderRadius: '12px',
    border: 'none',
    cursor: 'pointer',
    transition: 'all 0.2s ease',
    minWidth: '160px',
  },
  buttonStart: {
    backgroundColor: '#22c55e',
    color: 'white',
  },
  buttonStop: {
    backgroundColor: '#ef4444',
    color: 'white',
  },
  buttonDisabled: {
    backgroundColor: '#9ca3af',
    cursor: 'not-allowed',
  },
  overlay: {
    position: 'fixed',
    inset: 0,
    backgroundColor: 'rgba(0, 0, 0, 0.5)',
    display: 'flex',
    alignItems: 'flex-end',
    justifyContent: 'center',
    zIndex: 50,
    padding: '16px',
  },
  modal: {
    backgroundColor: 'white',
    borderRadius: '16px 16px 0 0',
    padding: '24px',
    width: '100%',
    maxWidth: '400px',
    marginBottom: 'env(safe-area-inset-bottom)',
  },
  modalTitle: {
    fontSize: '18px',
    fontWeight: 600,
    marginBottom: '8px',
    color: '#111827',
  },
  modalMessage: {
    fontSize: '14px',
    color: '#6b7280',
    marginBottom: '24px',
  },
  modalButtons: {
    display: 'flex',
    gap: '12px',
  },
  modalButton: {
    flex: 1,
    padding: '14px',
    borderRadius: '10px',
    border: 'none',
    fontSize: '16px',
    fontWeight: 500,
    cursor: 'pointer',
  },
  cancelButton: {
    backgroundColor: '#f3f4f6',
    color: '#374151',
  },
  confirmButton: {
    backgroundColor: '#ef4444',
    color: 'white',
  },
};

export function StartStopButton({
  children,
  onStart,
  onStop,
  onError,
  confirmStop = true,
  confirmMessage = 'Are you sure you want to stop tracking? Your current location will be saved.',
  className,
  style,
  disabled,
}: StartStopButtonProps) {
  const { status, startTracking, stopTracking } = useMileageTracker();
  const [showConfirm, setShowConfirm] = useState(false);
  const isTracking = status === 'tracking';
  const isLoading = status === 'starting' || status === 'stopping';

  const handleClick = useCallback(async () => {
    if (isLoading || disabled) return;

    if (isTracking) {
      if (confirmStop) {
        setShowConfirm(true);
      } else {
        await handleStop();
      }
    } else {
      await handleStart();
    }
  }, [isTracking, isLoading, disabled, confirmStop]);

  const handleStart = async () => {
    try {
      await startTracking();
      onStart?.();
    } catch (error) {
      onError?.(error instanceof Error ? error : new Error(String(error)));
    }
  };

  const handleStop = async () => {
    setShowConfirm(false);
    try {
      await stopTracking();
      onStop?.();
    } catch (error) {
      onError?.(error instanceof Error ? error : new Error(String(error)));
    }
  };

  const handleCancel = () => {
    setShowConfirm(false);
  };

  if (children) {
    return (
      <>
        {children({ status, isTracking, onClick: handleClick })}
        {showConfirm && (
          <ConfirmModal
            message={confirmMessage}
            onConfirm={handleStop}
            onCancel={handleCancel}
          />
        )}
      </>
    );
  }

  const buttonStyle: CSSProperties = {
    ...defaultStyles.button,
    ...(isTracking ? defaultStyles.buttonStop : defaultStyles.buttonStart),
    ...(isLoading || disabled ? defaultStyles.buttonDisabled : {}),
    ...style,
  };

  return (
    <>
      <button
        onClick={handleClick}
        disabled={isLoading || disabled}
        className={className}
        style={buttonStyle}
        type="button"
      >
        {isLoading
          ? status === 'starting'
            ? 'Starting...'
            : 'Stopping...'
          : isTracking
          ? 'Stop'
          : 'Start'}
      </button>
      {showConfirm && (
        <ConfirmModal
          message={confirmMessage}
          onConfirm={handleStop}
          onCancel={handleCancel}
        />
      )}
    </>
  );
}

interface ConfirmModalProps {
  message: string;
  onConfirm: () => void;
  onCancel: () => void;
}

function ConfirmModal({ message, onConfirm, onCancel }: ConfirmModalProps) {
  return (
    <div style={defaultStyles.overlay} onClick={onCancel}>
      <div style={defaultStyles.modal} onClick={(e) => e.stopPropagation()}>
        <div style={defaultStyles.modalTitle}>End Tracking?</div>
        <div style={defaultStyles.modalMessage}>{message}</div>
        <div style={defaultStyles.modalButtons}>
          <button
            style={{ ...defaultStyles.modalButton, ...defaultStyles.cancelButton }}
            onClick={onCancel}
            type="button"
          >
            Cancel
          </button>
          <button
            style={{ ...defaultStyles.modalButton, ...defaultStyles.confirmButton }}
            onClick={onConfirm}
            type="button"
          >
            End Tracking
          </button>
        </div>
      </div>
    </div>
  );
}
