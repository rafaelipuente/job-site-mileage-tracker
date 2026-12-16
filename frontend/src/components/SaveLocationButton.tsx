import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { saveLocation, type SaveLocationError } from "../api/stops";
import { useGeolocation } from "../hooks/useGeolocation";

export function SaveLocationButton() {
  const queryClient = useQueryClient();
  const { getCurrentPosition } = useGeolocation();
  const [error, setError] = useState<string | null>(null);
  const [showSuccess, setShowSuccess] = useState(false);

  const mutation = useMutation({
    mutationFn: async () => {
      const position = await getCurrentPosition();
      return saveLocation(
        position.coords.latitude,
        position.coords.longitude,
        position.coords.accuracy,
        position.coords.speed ?? undefined
      );
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["today"] });
      setError(null);
      setShowSuccess(true);
      setTimeout(() => setShowSuccess(false), 2000);
    },
    onError: (err: Error & { cause?: SaveLocationError }) => {
      if (err.cause?.code === "moving_too_fast") {
        setError(
          `Slow down! Moving at ${err.cause.speed_mph?.toFixed(0)} mph. ` +
          `Save only when below ${err.cause.threshold_mph?.toFixed(0)} mph.`
        );
      } else {
        setError(err.message);
      }
    },
  });

  return (
    <div className="w-full">
      <button
        onClick={() => mutation.mutate()}
        disabled={mutation.isPending}
        className={`
          w-full py-3 px-4 rounded-full font-semibold text-sm
          transition-all duration-200
          disabled:opacity-50
          active:scale-[0.98]
        `}
        style={{
          background: showSuccess 
            ? 'linear-gradient(135deg, var(--iridescent-cyan), var(--iridescent-teal))'
            : 'var(--glass-bg)',
          backdropFilter: 'blur(var(--glass-blur))',
          WebkitBackdropFilter: 'blur(var(--glass-blur))',
          border: showSuccess ? 'none' : '1px solid var(--glass-border)',
          boxShadow: 'var(--glass-shadow)',
          color: showSuccess ? 'white' : 'var(--accent-primary)',
        }}
      >
        {mutation.isPending ? (
          <span className="flex items-center justify-center gap-2">
            <span className="w-4 h-4 border-2 border-current border-t-transparent rounded-full animate-spin" />
            Saving...
          </span>
        ) : showSuccess ? (
          <span className="flex items-center justify-center gap-2">
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
            </svg>
            Saved!
          </span>
        ) : (
          <span className="flex items-center justify-center gap-2">
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
            </svg>
            Save This Location
          </span>
        )}
      </button>
      
      {error && (
        <div 
          className="mt-3 glass-card px-4 py-3 text-sm text-center"
          style={{ 
            background: 'rgba(255, 69, 58, 0.1)',
            borderColor: 'rgba(255, 69, 58, 0.3)',
            color: 'var(--accent-danger)'
          }}
        >
          {error}
        </div>
      )}
    </div>
  );
}
