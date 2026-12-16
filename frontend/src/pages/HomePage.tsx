import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { StartStopButton } from "../components/StartStopButton";
import { ElapsedTimer } from "../components/ElapsedTimer";
import { SaveLocationButton } from "../components/SaveLocationButton";
import { useGeolocation } from "../hooks/useGeolocation";
import { getToday, startStop, stopStop, type Workday } from "../api/stops";

export function HomePage() {
  const queryClient = useQueryClient();
  const { getCurrentPosition, error: geoError } = useGeolocation();

  const { data: workday, isLoading } = useQuery<Workday | null>({
    queryKey: ["today"],
    queryFn: getToday,
    refetchInterval: 30000,
  });

  const startMutation = useMutation({
    mutationFn: async () => {
      const position = await getCurrentPosition();
      return startStop(
        position.coords.latitude,
        position.coords.longitude,
        position.coords.accuracy
      );
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["today"] });
    },
  });

  const stopMutation = useMutation({
    mutationFn: async () => {
      if (!workday?.active_stop) throw new Error("No active stop");
      return stopStop(workday.active_stop.id);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["today"] });
    },
  });

  const isActive = !!workday?.active_stop;
  const activeStop = workday?.active_stop;
  const error = geoError || startMutation.error?.message || stopMutation.error?.message;

  if (isLoading) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <div style={{ color: 'var(--text-secondary)' }}>Loading...</div>
      </div>
    );
  }

  return (
    <div 
      className="flex-1 flex flex-col items-center justify-center px-6"
      style={{ paddingBottom: 'calc(80px + env(safe-area-inset-bottom, 0px))' }}
    >
      <div className="flex-1 flex flex-col items-center justify-center w-full max-w-md">
        {error && (
          <div className="mb-6 w-full glass-card px-4 py-3 text-sm text-center" style={{ 
            background: 'rgba(255, 69, 58, 0.1)',
            borderColor: 'rgba(255, 69, 58, 0.3)',
            color: 'var(--accent-danger)'
          }}>
            {error}
          </div>
        )}

        {isActive && activeStop && (
          <div className="mb-10 text-center">
            <ElapsedTimer startTime={activeStop.arrived_at} />
          </div>
        )}

        <StartStopButton
          isActive={isActive}
          onStart={async () => { await startMutation.mutateAsync(); }}
          onStop={async () => { await stopMutation.mutateAsync(); }}
          disabled={startMutation.isPending || stopMutation.isPending}
        />

        <div className="mt-10 text-center px-4">
          {isActive && activeStop ? (
            <>
              <p className="text-sm mb-2 uppercase tracking-wider font-medium" style={{ color: 'var(--text-tertiary)' }}>
                Currently at
              </p>
              <p className="text-lg font-medium leading-relaxed" style={{ color: 'var(--text-primary)' }}>
                {activeStop.address}
              </p>
            </>
          ) : (
            <p className="text-base" style={{ color: 'var(--text-tertiary)' }}>
              Tap Start when you arrive at a job site
            </p>
          )}
        </div>

        {workday && !isActive && workday.stops.length > 0 && (
          <div className="mt-10 grid grid-cols-2 gap-4 text-center w-full max-w-xs">
            <StatCard 
              value={formatMinutes(workday.total_on_site_minutes)}
              label="on site"
            />
            <StatCard 
              value={`${parseFloat(workday.total_miles).toFixed(1)}`}
              label="miles"
            />
          </div>
        )}

        {workday && (
          <div className="mt-8 w-full max-w-xs">
            <SaveLocationButton />
          </div>
        )}
      </div>
    </div>
  );
}

function StatCard({ value, label }: { value: string; label: string }) {
  return (
    <div className="glass-card py-5 px-4">
      <p className="text-3xl font-semibold tracking-tight" style={{ color: 'var(--text-primary)' }}>
        {value}
      </p>
      <p className="text-xs mt-1 uppercase tracking-wider font-medium" style={{ color: 'var(--text-secondary)' }}>
        {label}
      </p>
    </div>
  );
}

function formatMinutes(minutes: number): string {
  const hours = Math.floor(minutes / 60);
  const mins = minutes % 60;
  if (hours === 0) return `${mins}m`;
  return `${hours}h ${mins}m`;
}
