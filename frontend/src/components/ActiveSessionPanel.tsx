import { ElapsedTimer } from "./ElapsedTimer";

interface ActiveSessionPanelProps {
  timerStart: string;
  address: string | null;
  isOffline: boolean;
  onStop: () => Promise<void>;
  disabled: boolean;
  todayStats?: {
    totalMinutes: number;
    totalMiles: string;
    stopCount: number;
  };
}

export function ActiveSessionPanel({
  timerStart,
  address,
  isOffline,
  onStop,
  disabled,
  todayStats,
}: ActiveSessionPanelProps) {
  return (
    <div className="w-full max-w-md">
      <div 
        className="glass-card px-6 py-6 mb-6"
        style={{
          background: 'linear-gradient(135deg, rgba(0, 200, 150, 0.15) 0%, rgba(0, 150, 200, 0.1) 100%)',
          borderColor: 'rgba(0, 200, 150, 0.3)',
        }}
      >
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <span 
              className="w-3 h-3 rounded-full animate-pulse"
              style={{ backgroundColor: '#00c896' }}
            />
            <span 
              className="text-sm font-semibold uppercase tracking-wider"
              style={{ color: '#00c896' }}
            >
              Tracking Active
            </span>
          </div>
        </div>

        <div className="text-center mb-5">
          <ElapsedTimer startTime={timerStart} size="large" />
        </div>

        <div className="text-center mb-5">
          <p 
            className="text-xs uppercase tracking-wider font-medium mb-1"
            style={{ color: 'var(--text-tertiary)' }}
          >
            {isOffline ? 'Location (offline)' : 'Currently at'}
          </p>
          <p 
            className="text-base font-medium leading-relaxed"
            style={{ color: 'var(--text-primary)' }}
          >
            {address || 'Waiting for location sync...'}
          </p>
        </div>

        {todayStats && todayStats.stopCount > 0 && (
          <div 
            className="flex justify-center gap-6 pt-4 border-t"
            style={{ borderColor: 'rgba(255,255,255,0.1)' }}
          >
            <div className="text-center">
              <p className="text-lg font-semibold" style={{ color: 'var(--text-primary)' }}>
                {formatMinutes(todayStats.totalMinutes)}
              </p>
              <p className="text-xs uppercase tracking-wider" style={{ color: 'var(--text-tertiary)' }}>
                today
              </p>
            </div>
            <div className="text-center">
              <p className="text-lg font-semibold" style={{ color: 'var(--text-primary)' }}>
                {parseFloat(todayStats.totalMiles).toFixed(1)} mi
              </p>
              <p className="text-xs uppercase tracking-wider" style={{ color: 'var(--text-tertiary)' }}>
                driven
              </p>
            </div>
            <div className="text-center">
              <p className="text-lg font-semibold" style={{ color: 'var(--text-primary)' }}>
                {todayStats.stopCount}
              </p>
              <p className="text-xs uppercase tracking-wider" style={{ color: 'var(--text-tertiary)' }}>
                {todayStats.stopCount === 1 ? 'stop' : 'stops'}
              </p>
            </div>
          </div>
        )}
      </div>

      <button
        onClick={onStop}
        disabled={disabled}
        className="w-full py-4 px-6 rounded-2xl font-semibold text-lg uppercase tracking-wider transition-all"
        style={{
          background: 'linear-gradient(135deg, rgba(255, 69, 58, 0.9) 0%, rgba(255, 100, 80, 0.9) 100%)',
          color: 'white',
          opacity: disabled ? 0.5 : 1,
        }}
      >
        {disabled ? 'Ending...' : 'End Stop'}
      </button>

      {isOffline && (
        <p 
          className="mt-4 text-sm text-center"
          style={{ color: 'var(--text-secondary)' }}
        >
          📡 Saved locally. Will sync when online.
        </p>
      )}
    </div>
  );
}

function formatMinutes(minutes: number): string {
  const hours = Math.floor(minutes / 60);
  const mins = minutes % 60;
  if (hours === 0) return `${mins}m`;
  return `${hours}h ${mins}m`;
}
