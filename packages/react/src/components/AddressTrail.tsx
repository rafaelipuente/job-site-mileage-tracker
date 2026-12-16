/**
 * Address trail component showing saved locations and drove-via addresses.
 */

import React, { useEffect, useState, type CSSProperties } from 'react';
import { useMileageTracker } from '../context';
import type { SavedLocation } from '@mileage-tracker/core';

interface LocationWithDroveVia extends SavedLocation {
  droveVia: Array<{ address: string; recorded_at: string }>;
}

export interface AddressTrailProps {
  /** Refresh interval in milliseconds */
  refreshInterval?: number;
  /** Show drove-via addresses */
  showDroveVia?: boolean;
  /** Maximum number of locations to show */
  maxLocations?: number;
  /** Additional class name */
  className?: string;
  /** Additional inline styles */
  style?: CSSProperties;
  /** Custom render function for a location */
  renderLocation?: (location: LocationWithDroveVia, index: number) => React.ReactNode;
  /** Called when data is loaded */
  onLoad?: (locations: LocationWithDroveVia[]) => void;
  /** Called when an error occurs */
  onError?: (error: Error) => void;
}

const defaultStyles: Record<string, CSSProperties> = {
  container: {
    display: 'flex',
    flexDirection: 'column',
    gap: '16px',
  },
  location: {
    backgroundColor: 'white',
    borderRadius: '12px',
    padding: '16px',
    boxShadow: '0 1px 3px rgba(0, 0, 0, 0.1)',
  },
  locationHeader: {
    display: 'flex',
    alignItems: 'flex-start',
    gap: '12px',
  },
  locationIcon: {
    width: '24px',
    height: '24px',
    color: '#3b82f6',
    flexShrink: 0,
  },
  locationContent: {
    flex: 1,
    minWidth: 0,
  },
  locationAddress: {
    fontSize: '15px',
    fontWeight: 500,
    color: '#111827',
    lineHeight: 1.4,
  },
  locationMeta: {
    display: 'flex',
    alignItems: 'center',
    gap: '8px',
    marginTop: '4px',
    fontSize: '13px',
    color: '#6b7280',
  },
  badge: {
    display: 'inline-flex',
    alignItems: 'center',
    padding: '2px 8px',
    borderRadius: '9999px',
    fontSize: '11px',
    fontWeight: 500,
    textTransform: 'uppercase',
  },
  badgeManual: {
    backgroundColor: '#dbeafe',
    color: '#1d4ed8',
  },
  badgeAuto: {
    backgroundColor: '#dcfce7',
    color: '#15803d',
  },
  droveVia: {
    marginTop: '12px',
    paddingLeft: '36px',
  },
  droveViaLabel: {
    fontSize: '12px',
    fontWeight: 500,
    color: '#9ca3af',
    marginBottom: '6px',
  },
  droveViaItem: {
    fontSize: '13px',
    color: '#6b7280',
    lineHeight: 1.6,
  },
  empty: {
    textAlign: 'center',
    padding: '32px',
    color: '#9ca3af',
  },
  loading: {
    textAlign: 'center',
    padding: '32px',
    color: '#9ca3af',
  },
};

export function AddressTrail({
  refreshInterval = 30000,
  showDroveVia = true,
  maxLocations,
  className,
  style,
  renderLocation,
  onLoad,
  onError,
}: AddressTrailProps) {
  const { tracker, status } = useMileageTracker();
  const [locations, setLocations] = useState<LocationWithDroveVia[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);

  useEffect(() => {
    if (!tracker) return;

    const loadData = async () => {
      try {
        const data = await tracker.getTodayLocations();
        
        const locationsWithDroveVia: LocationWithDroveVia[] = data.locations.map((loc) => ({
          ...loc,
          droveVia: data.passed_addresses[loc.id] || [],
        }));

        const sorted = locationsWithDroveVia.sort(
          (a, b) => new Date(b.saved_at).getTime() - new Date(a.saved_at).getTime()
        );

        const limited = maxLocations ? sorted.slice(0, maxLocations) : sorted;
        
        setLocations(limited);
        setError(null);
        onLoad?.(limited);
      } catch (err) {
        const error = err instanceof Error ? err : new Error(String(err));
        setError(error);
        onError?.(error);
      } finally {
        setIsLoading(false);
      }
    };

    loadData();

    if (status === 'tracking') {
      const interval = setInterval(loadData, refreshInterval);
      return () => clearInterval(interval);
    }
  }, [tracker, status, refreshInterval, maxLocations, onLoad, onError]);

  if (isLoading) {
    return (
      <div style={{ ...defaultStyles.loading, ...style }} className={className}>
        Loading...
      </div>
    );
  }

  if (error) {
    return (
      <div style={{ ...defaultStyles.empty, ...style }} className={className}>
        Failed to load locations
      </div>
    );
  }

  if (locations.length === 0) {
    return (
      <div style={{ ...defaultStyles.empty, ...style }} className={className}>
        No saved locations yet
      </div>
    );
  }

  return (
    <div style={{ ...defaultStyles.container, ...style }} className={className}>
      {locations.map((location, index) =>
        renderLocation ? (
          renderLocation(location, index)
        ) : (
          <DefaultLocationCard
            key={location.id}
            location={location}
            showDroveVia={showDroveVia}
          />
        )
      )}
    </div>
  );
}

function DefaultLocationCard({
  location,
  showDroveVia,
}: {
  location: LocationWithDroveVia;
  showDroveVia: boolean;
}) {
  const time = new Date(location.saved_at).toLocaleTimeString([], {
    hour: 'numeric',
    minute: '2-digit',
  });

  const isManual = location.source === 'manual';

  return (
    <div style={defaultStyles.location}>
      <div style={defaultStyles.locationHeader}>
        <LocationPinIcon style={defaultStyles.locationIcon} />
        <div style={defaultStyles.locationContent}>
          <div style={defaultStyles.locationAddress}>{location.address}</div>
          <div style={defaultStyles.locationMeta}>
            <span>{time}</span>
            <span
              style={{
                ...defaultStyles.badge,
                ...(isManual ? defaultStyles.badgeManual : defaultStyles.badgeAuto),
              }}
            >
              {isManual ? 'Manual' : 'Auto'}
            </span>
          </div>
        </div>
      </div>

      {showDroveVia && location.droveVia.length > 0 && (
        <div style={defaultStyles.droveVia}>
          <div style={defaultStyles.droveViaLabel}>Drove via</div>
          {location.droveVia.map((addr, i) => (
            <div key={i} style={defaultStyles.droveViaItem}>
              {addr.address}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function LocationPinIcon({ style }: { style?: CSSProperties }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="currentColor"
      style={style}
    >
      <path d="M12 2C8.13 2 5 5.13 5 9c0 5.25 7 13 7 13s7-7.75 7-13c0-3.87-3.13-7-7-7zm0 9.5c-1.38 0-2.5-1.12-2.5-2.5s1.12-2.5 2.5-2.5 2.5 1.12 2.5 2.5-1.12 2.5-2.5 2.5z" />
    </svg>
  );
}
