import { useState } from 'react';

export function useManualSolver<Inputs, Result>(endpoint: string, inputs: Inputs | null, failure: string) {
  type Run = { inputs: Inputs } & ({ result: Result } | { error: string });
  const [pending, setPending] = useState(false);
  const [run, setRun] = useState<Run | null>(null);

  async function trace() {
    if (!inputs || pending) return;
    setPending(true);
    setRun(null);
    try {
      const response = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(inputs),
        signal: AbortSignal.timeout(60000),
      });
      if (response.status === 422 || response.status === 503) {
        const body = await response.json();
        if (typeof body.detail === 'string') {
          setRun({ inputs, error: body.detail });
          return;
        }
      }
      if (!response.ok) throw new Error(failure);
      setRun({ inputs, result: await response.json() });
    } catch {
      setRun({ inputs, error: failure });
    } finally {
      setPending(false);
    }
  }

  const current = inputs === run?.inputs ? run : null;
  return {
    trace, pending, valid: inputs !== null, stale: run !== null && current === null,
    error: current && 'error' in current ? current.error : null,
    completed: current && 'result' in current ? current : null,
  };
}
