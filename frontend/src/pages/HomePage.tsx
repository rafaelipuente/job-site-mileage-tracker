import { useEffect, useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { StartStopButton } from "../components/StartStopButton";
import { ElapsedTimer } from "../components/ElapsedTimer";
import { SaveLocationButton } from "../components/SaveLocationButton";
import { useGeolocation } from "../hooks/useGeolocation";
import { getToday, type Workday } from "../api/stops";
import {
  captureStart,
  captureStop,
  flushDriveQueue,
  liveDriveApi,
  loadDriveQueue,
  localActiveSince,
  trackingLooksActive,
  type DriveOp,
} from "../services/driveQueue";

export function HomePage() {
  const queryClient = useQueryClient();
  const { getCurrentPosition, error: geoError } = useGeolocation();
  const [queue, setQueue] = useState<DriveOp[]>(() => loadDriveQueue());

  const { data: workday, isLoading } = useQuery<Workday | null>({
    queryKey: ["today"],
    queryFn: getToday,
    refetchInterval: 30000,
  });

  useEffect(() => {
    let cancelled = false;
    const uploadSavedDrives = async () => {
      try {
        const result = await flushDriveQueue(liveDriveApi());
        if (!cancelled && result.synced > 0) {
          queryClient.invalidateQueries({ queryKey: ["today"] });
        }
      } catch {
        // The taps stay in device storage for the next attempt.
      }
      if (!cancelled) setQueue(loadDriveQueue());
    };
    void uploadSavedDrives();
    window.addEventListener("online", uploadSavedDrives);
    const timer = window.setInterval(uploadSavedDrives, 20000);
    return () => {
      cancelled = true;
      window.removeEventListener("online", uploadSavedDrives);
      window.clearInterval(timer);
    };
  }, [queryClient]);

  const startMutation = useMutation({
    mutationFn: async () => {
      const position = await getCurrentPosition();
      const api = liveDriveApi();
      const result = await captureStart(
        {
          lat: position.coords.latitude,
          lng: position.coords.longitude,
          accuracy_m: position.coords.accuracy ?? 0,
        },
        api
      );
      if (result.queued) await flushDriveQueue(api);
      setQueue(loadDriveQueue());
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["today"] });
    },
  });

  const stopMutation = useMutation({
    mutationFn: async () => {
      const api = liveDriveApi();
      const result = await captureStop({ stopId: workday?.active_stop?.id }, api);
      if (result.queued) await flushDriveQueue(api);
      setQueue(loadDriveQueue());
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["today"] });
    },
  });

  const isActive = trackingLooksActive(!!workday?.active_stop, queue);
  const activeStop = workday?.active_stop;
  const timerStart = activeStop?.arrived_at ?? localActiveSince(queue);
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

        {isActive && timerStart && (
          <div className="mb-10 text-center">
            <ElapsedTimer startTime={timerStart} />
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
          ) : isActive ? (
            <p className="text-base" style={{ color: 'var(--text-secondary)' }}>
              Saved on this phone. It will upload when you have signal.
            </p>
          ) : (
            <p className="text-base" style={{ color: 'var(--text-tertiary)' }}>
              Tap Start when you arrive at a job site
            </p>
          )}
        </div>

        {queue.length > 0 && !(isActive && !activeStop) && (
          <p className="mt-6 text-sm text-center" style={{ color: 'var(--text-secondary)' }}>
            Saved on this phone. It will upload when you have signal.
          </p>
        )}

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
