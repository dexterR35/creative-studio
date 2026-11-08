import { useEffect, useRef, useState } from 'react';

// The ref closes the same-render click/Enter race; state supplies immediate UI feedback.
export function useSubmissionGuard(cooldownMs = 1500) {
  const locked = useRef(false);
  const [busy, setBusy] = useState(false);
  const [coolingDown, setCoolingDown] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const mounted = useRef(true);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; clearTimeout(timer.current); }; }, []);
  const run = async <T,>(submit: () => Promise<T>): Promise<T | undefined> => {
    if (locked.current) return;
    locked.current = true;
    setBusy(true);
    try { return await submit(); }
    finally {
      if (mounted.current) { setBusy(false); setCoolingDown(true); }
      timer.current = setTimeout(() => {
        locked.current = false;
        if (mounted.current) setCoolingDown(false);
      }, cooldownMs);
    }
  };
  return { run, busy, coolingDown, disabled: busy || coolingDown };
}
