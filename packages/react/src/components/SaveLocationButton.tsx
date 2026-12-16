/**
 * Save location button with speed filter handling.
 */

import { useCallback, useState, type ReactNode, type CSSProperties } from 'react';
import { useMileageTracker } from '../context';
import { MileageTrackerError, type SavedLocation } from '@mileage-tracker/core';

export interface SaveLocationButtonProps {
  /** Custom render function for the button */
  children?: (props: {
    canSave: boolean;
    isMoving: boolean;
    speedMph: number | null;
    isSaving: boolean;
    onClick: () => void;
  }) => ReactNode;
  /** Called when location is saved successfully */
  onSaved?: (location: SavedLocation) => void;
  /** Called when save is blocked due to speed */
  onSpeedBlock?: (speedMph: number | null) => void;
  /** Called when an error occurs */
  onError?: (error: Error) => void;
  /** Additional class name */
  className?: string;
  /** Additional inline styles */
  style?: CSSProperties;
  /** Disabled state */
  disabled?: boolean;
}

const defaultStyles: Record<string, CSSProperties> = {
  button: {
    padding: '14px 24px',
    fontSize: '16px',
    fontWeight: 500,
    borderRadius: '10px',
    border: 'none',
    cursor: 'pointer',
    transition: 'all 0.2s ease',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    gap: '8px',
  },
  buttonEnabled: {
    backgroundColor: '#3b82f6',
    color: 'white',
  },
  buttonDisabled: {
    backgroundColor: '#9ca3af',
    cursor: 'not-allowed',
    color: '#e5e7eb',
  },
  icon: {
    width: '20px',
    height: '20px',
  },
};

export function SaveLocationButton({
  children,
  onSaved,
  onSpeedBlock,
  onError,
  className,
  style,
  disabled,
}: SaveLocationButtonProps) {
  const { speedStatus, saveLocation, status } = useMileageTracker();
  const [isSaving, setIsSaving] = useState(false);

  const { canSave, isMoving, speedMph } = speedStatus;
  const isTracking = status === 'tracking';
  const isDisabled = disabled || isSaving || !isTracking;

  const handleClick = useCallback(async () => {
    if (isDisabled) return;

    if (!canSave) {
      onSpeedBlock?.(speedMph);
      return;
    }

    setIsSaving(true);
    try {
      const location = await saveLocation();
      onSaved?.(location);
    } catch (error) {
      if (
        error instanceof MileageTrackerError &&
        error.code === 'moving_too_fast'
      ) {
        onSpeedBlock?.(speedMph);
      } else {
        onError?.(error instanceof Error ? error : new Error(String(error)));
      }
    } finally {
      setIsSaving(false);
    }
  }, [isDisabled, canSave, speedMph, saveLocation, onSaved, onSpeedBlock, onError]);

  if (children) {
    return <>{children({ canSave, isMoving, speedMph, isSaving, onClick: handleClick })}</>;
  }

  const buttonStyle: CSSProperties = {
    ...defaultStyles.button,
    ...(isDisabled || !canSave
      ? defaultStyles.buttonDisabled
      : defaultStyles.buttonEnabled),
    ...style,
  };

  return (
    <button
      onClick={handleClick}
      disabled={isDisabled}
      className={className}
      style={buttonStyle}
      type="button"
      aria-label={
        !isTracking
          ? 'Start tracking to save locations'
          : !canSave
          ? `Cannot save while moving (${speedMph?.toFixed(0) ?? '?'} mph)`
          : 'Save current location'
      }
    >
      <LocationIcon style={defaultStyles.icon} />
      {isSaving ? 'Saving...' : 'Save Location'}
    </button>
  );
}

function LocationIcon({ style }: { style?: CSSProperties }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      style={style}
    >
      <path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z" />
      <circle cx="12" cy="10" r="3" />
    </svg>
  );
}
