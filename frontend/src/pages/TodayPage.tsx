import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { getToday, type Workday, type Stop, type Leg, type SavedLocation } from "../api/stops";

export function TodayPage() {
  const { data: workday, isLoading } = useQuery<Workday | null>({
    queryKey: ["today"],
    queryFn: getToday,
    refetchInterval: 30000,
  });

  if (isLoading) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <div style={{ color: 'var(--text-secondary)' }}>Loading...</div>
      </div>
    );
  }

  if (!workday || workday.stops.length === 0) {
    return (
      <div 
        className="flex-1 flex flex-col items-center justify-center px-6"
        style={{ paddingBottom: 'calc(80px + env(safe-area-inset-bottom, 0px))' }}
      >
        <div className="text-center">
          <div className="inline-flex items-center justify-center w-16 h-16 rounded-full glass-card mb-4">
            <svg className="w-8 h-8" style={{ color: 'var(--text-tertiary)' }} fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" />
            </svg>
          </div>
          <p className="text-xl font-medium mb-2" style={{ color: 'var(--text-primary)' }}>No stops logged today</p>
          <p style={{ color: 'var(--text-secondary)' }}>Go to Home and tap Start at your first job site</p>
        </div>
      </div>
    );
  }

  const savedLocations = workday.saved_locations || [];

  return (
    <div 
      className="flex-1 overflow-y-auto"
      style={{ paddingBottom: 'calc(80px + env(safe-area-inset-bottom, 0px))' }}
    >
      <header 
        className="sticky top-0 z-10 glass-heavy"
        style={{ 
          paddingTop: 'max(12px, env(safe-area-inset-top))',
          borderBottom: '1px solid var(--glass-border)'
        }}
      >
        <div className="max-w-lg mx-auto px-4 py-3">
          <h1 className="text-xl font-semibold tracking-tight" style={{ color: 'var(--text-primary)' }}>Today</h1>
          <div className="flex gap-4 mt-2">
            <StatPill 
              value={formatMinutes(workday.total_on_site_minutes)}
              label="on site"
            />
            <StatPill 
              value={`${parseFloat(workday.total_miles).toFixed(1)} mi`}
              label="driven"
            />
            {savedLocations.length > 0 && (
              <StatPill 
                value={savedLocations.length.toString()}
                label="saved"
              />
            )}
          </div>
        </div>
      </header>

      <div className="max-w-lg mx-auto px-4 py-4">
        <div className="relative">
          <div 
            className="absolute left-[19px] top-0 bottom-0 w-0.5 rounded-full"
            style={{ background: 'var(--glass-border)' }}
          />

          {workday.stops.map((stop) => {
            const leg = workday.legs.find((l) => l.to_stop_id === stop.id);
            return (
              <div key={stop.id}>
                {leg && <LegRow leg={leg} />}
                <StopCard stop={stop} isActive={stop.left_at === null} />
              </div>
            );
          })}

          {savedLocations.filter(loc => loc.source === "manual").map((loc) => (
            <SavedLocationCard key={loc.id} location={loc} />
          ))}
        </div>
      </div>
    </div>
  );
}

function StatPill({ value, label }: { value: string; label: string }) {
  return (
    <div className="glass-pill px-3 py-1.5 flex items-baseline gap-1.5">
      <span className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>{value}</span>
      <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>{label}</span>
    </div>
  );
}

function SourceBadge({ source }: { source: string }) {
  const label = source === "manual" ? "Manual" : source === "auto_dwell" ? "Auto" : "Auto";
  const bgColor = source === "manual" 
    ? 'linear-gradient(135deg, var(--iridescent-cyan), var(--iridescent-teal))' 
    : 'linear-gradient(135deg, var(--iridescent-violet), var(--iridescent-pink))';
  
  return (
    <span 
      className="text-[10px] font-semibold px-2 py-0.5 rounded-full uppercase tracking-wide"
      style={{ background: bgColor, color: 'white' }}
    >
      {label}
    </span>
  );
}

function StopCard({ stop, isActive }: { stop: Stop; isActive: boolean }) {
  const arrivedAt = new Date(stop.arrived_at);
  const leftAt = stop.left_at ? new Date(stop.left_at) : null;

  const duration = leftAt
    ? Math.round((leftAt.getTime() - arrivedAt.getTime()) / 60000)
    : null;

  return (
    <div className="relative flex gap-3 pb-4">
      <div
        className="relative z-10 w-10 h-10 rounded-full flex items-center justify-center flex-shrink-0 glass-card"
        style={{ 
          background: isActive 
            ? 'linear-gradient(135deg, var(--iridescent-cyan), var(--iridescent-teal))' 
            : 'var(--glass-bg-heavy)'
        }}
      >
        <svg
          className="w-5 h-5"
          style={{ color: isActive ? 'white' : 'var(--text-secondary)' }}
          fill="currentColor"
          viewBox="0 0 24 24"
        >
          <path d="M12 2C8.13 2 5 5.13 5 9c0 5.25 7 13 7 13s7-7.75 7-13c0-3.87-3.13-7-7-7zm0 9.5c-1.38 0-2.5-1.12-2.5-2.5s1.12-2.5 2.5-2.5 2.5 1.12 2.5 2.5-1.12 2.5-2.5 2.5z"/>
        </svg>
      </div>

      <div className="flex-1 glass-card p-4">
        <div className="flex items-start justify-between gap-2">
          <p className="font-medium leading-snug flex-1" style={{ color: 'var(--text-primary)' }}>{stop.address}</p>
          <SourceBadge source={stop.source} />
        </div>
        <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
          <span style={{ color: 'var(--text-secondary)' }}>
            {formatTime(arrivedAt)}
            {leftAt ? ` – ${formatTime(leftAt)}` : ""}
          </span>
          {duration !== null && (
            <span style={{ color: 'var(--text-secondary)' }}>{formatMinutes(duration)}</span>
          )}
          {isActive && (
            <span className="flex items-center gap-1.5 font-medium" style={{ color: 'var(--iridescent-teal)' }}>
              <span 
                className="w-2 h-2 rounded-full"
                style={{ background: 'var(--iridescent-teal)', animation: 'pulse 2s infinite' }}
              />
              Active
            </span>
          )}
        </div>
      </div>
    </div>
  );
}

function SavedLocationCard({ location }: { location: SavedLocation }) {
  const arrivedAt = new Date(location.arrived_at);

  return (
    <div className="relative flex gap-3 pb-4">
      <div 
        className="relative z-10 w-10 h-10 rounded-full flex items-center justify-center flex-shrink-0"
        style={{ background: 'linear-gradient(135deg, var(--iridescent-cyan), var(--iridescent-violet))' }}
      >
        <svg className="w-5 h-5 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 5a2 2 0 012-2h10a2 2 0 012 2v16l-7-3.5L5 21V5z" />
        </svg>
      </div>

      <div className="flex-1 glass-card p-4 iridescent-glow">
        <div className="flex items-start justify-between gap-2">
          <p className="font-medium leading-snug flex-1" style={{ color: 'var(--text-primary)' }}>{location.address}</p>
          <SourceBadge source={location.source} />
        </div>
        <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
          <span style={{ color: 'var(--text-secondary)' }}>Saved at {formatTime(arrivedAt)}</span>
        </div>
      </div>
    </div>
  );
}

function LegRow({ leg }: { leg: Leg }) {
  const [showDroveVia, setShowDroveVia] = useState(false);
  const droveVia = leg.drove_via || [];
  const hasDroveVia = droveVia.length > 0;

  return (
    <div className="relative py-2">
      <div className="flex gap-3">
        <div className="w-10 flex justify-center">
          <svg
            className="w-4 h-4"
            style={{ color: 'var(--text-tertiary)' }}
            fill="currentColor"
            viewBox="0 0 24 24"
          >
            <path d="M12 16l-6-6h12z"/>
          </svg>
        </div>
        <div className="flex-1 flex items-center gap-2">
          <span className="text-sm" style={{ color: 'var(--text-secondary)' }}>
            {parseFloat(leg.miles).toFixed(1)} mi
            {leg.method === "haversine" && (
              <span style={{ color: 'var(--text-tertiary)' }} className="ml-1">(est.)</span>
            )}
          </span>
          {hasDroveVia && (
            <button
              onClick={() => setShowDroveVia(!showDroveVia)}
              className="text-xs font-medium flex items-center gap-1"
              style={{ color: 'var(--accent-primary)' }}
            >
              Drove via ({droveVia.length})
              <svg 
                className={`w-3 h-3 transition-transform ${showDroveVia ? "rotate-180" : ""}`}
                fill="currentColor" 
                viewBox="0 0 24 24"
              >
                <path d="M12 16l-6-6h12z"/>
              </svg>
            </button>
          )}
        </div>
      </div>
      
      {showDroveVia && droveVia.length > 0 && (
        <div className="ml-[52px] mt-2 space-y-1">
          {droveVia.map((address, idx) => (
            <div 
              key={idx}
              className="text-xs flex items-center gap-2"
              style={{ color: 'var(--text-secondary)' }}
            >
              <svg className="w-3 h-3 flex-shrink-0" style={{ color: 'var(--text-tertiary)' }} fill="currentColor" viewBox="0 0 24 24">
                <circle cx="12" cy="12" r="3"/>
              </svg>
              <span className="truncate">{address.address}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function formatTime(date: Date): string {
  return date.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
}

function formatMinutes(minutes: number): string {
  const hours = Math.floor(minutes / 60);
  const mins = minutes % 60;
  if (hours === 0) return `${mins}m`;
  return `${hours}h ${mins}m`;
}
