import { useMemo, useState } from 'react';
import { type Coverage } from './PropagationResults';
import { type Positions } from './sceneModel';

export type AntennaPattern = 'iso' | 'dipole';
export type RayPath = {
  kind: 'Direct' | 'Reflection';
  vertices_m: [number, number, number][];
  delay_ns: number;
  gain_db: number | null;
  cir_real: number;
  cir_imag: number;
};

type Request = Positions & { frequency_hz: number; tx_power_dbm: number; tx_pattern: AntennaPattern };
type Response = {
  engine: string;
  variant: string;
  paths: RayPath[];
  incoherent_power_dbm: number | null;
  coverage: Coverage | null;
  seed: number;
  path_samples: number;
  map_samples: number;
};

type Run = {
  inputs: Request;
} & ({ result: Response } | { error: string });

export function useRayTracing(positions: Positions, frequencyHz: number, power: number | null,
  pattern: AntennaPattern, resetVersion: number) {
  const [pending, setPending] = useState(false);
  const [run, setRun] = useState<Run | null>(null);
  const inputs = useMemo(() => (
    power !== null && power >= -120 && power <= 100 && frequencyHz >= 1e9 && frequencyHz <= 100e9
      ? { ...positions, frequency_hz: frequencyHz, tx_power_dbm: power, tx_pattern: pattern }
      : null
  ), [positions, frequencyHz, power, pattern, resetVersion]);

  async function trace() {
    if (!inputs || pending) return;
    setPending(true);
    setRun(null);
    try {
      const response = await fetch('/api/ray-tracing', {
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
      if (!response.ok) throw new Error('Ray-tracing request failed');
      setRun({ inputs, result: await response.json() });
    } catch {
      setRun({ inputs, error: 'The ray-tracing request did not complete. Check the local API and try again.' });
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
