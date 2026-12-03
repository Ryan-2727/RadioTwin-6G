import { useMemo } from 'react';
import { type Coverage } from './PropagationResults';
import { type Positions } from './sceneModel';
import { useManualSolver } from './useManualSolver';

export type AntennaPattern = 'iso' | 'dipole';
export type RayPath = {
  kind: 'Direct' | 'Reflection' | 'Diffraction';
  vertices_m: [number, number, number][];
  delay_ns: number;
  gain_db: number | null;
  cir_real: number;
  cir_imag: number;
};

export type RayTracingRequest = Positions & { frequency_hz: number; tx_power_dbm: number; tx_pattern: AntennaPattern };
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

export function useRayTracing(positions: Positions, frequencyHz: number, power: number | null,
  pattern: AntennaPattern, resetVersion: number) {
  const inputs = useMemo(() => (
    power !== null && power >= -120 && power <= 100 && frequencyHz >= 1e9 && frequencyHz <= 100e9
      ? { ...positions, frequency_hz: frequencyHz, tx_power_dbm: power, tx_pattern: pattern }
      : null
  ), [positions, frequencyHz, power, pattern, resetVersion]);
  return useManualSolver<RayTracingRequest, Response>('/api/ray-tracing', inputs,
    'The ray-tracing request did not complete. Check the local API and try again.');
}
