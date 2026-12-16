import { useState, useEffect } from "react";

interface ElapsedTimerProps {
  startTime: string;
}

export function ElapsedTimer({ startTime }: ElapsedTimerProps) {
  const [elapsed, setElapsed] = useState({ hours: 0, minutes: 0, seconds: 0 });

  useEffect(() => {
    const start = new Date(startTime).getTime();

    const update = () => {
      const now = Date.now();
      const diff = Math.floor((now - start) / 1000);
      setElapsed({
        hours: Math.floor(diff / 3600),
        minutes: Math.floor((diff % 3600) / 60),
        seconds: diff % 60,
      });
    };

    update();
    const interval = setInterval(update, 1000);
    return () => clearInterval(interval);
  }, [startTime]);

  return (
    <div className="flex items-baseline justify-center gap-1">
      {elapsed.hours > 0 && (
        <>
          <span 
            className="text-5xl font-semibold tabular-nums tracking-tight"
            style={{ color: 'var(--text-primary)' }}
          >
            {elapsed.hours}
          </span>
          <span 
            className="text-2xl font-medium mr-2"
            style={{ color: 'var(--text-secondary)' }}
          >h</span>
        </>
      )}
      <span 
        className="text-5xl font-semibold tabular-nums tracking-tight"
        style={{ color: 'var(--text-primary)' }}
      >
        {elapsed.minutes.toString().padStart(elapsed.hours > 0 ? 2 : 1, "0")}
      </span>
      <span 
        className="text-2xl font-medium mr-2"
        style={{ color: 'var(--text-secondary)' }}
      >m</span>
      <span 
        className="text-5xl font-semibold tabular-nums tracking-tight"
        style={{ color: 'var(--text-primary)' }}
      >
        {elapsed.seconds.toString().padStart(2, "0")}
      </span>
      <span 
        className="text-2xl font-medium"
        style={{ color: 'var(--text-secondary)' }}
      >s</span>
    </div>
  );
}
