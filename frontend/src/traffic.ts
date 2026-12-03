import { useEffect, useMemo, useState } from 'react';
import { type RayPath } from './rayTracing';
import { type Position } from './sceneModel';
import trafficRoute from '@scenes/trafficRoute.json';
import { useManualSolver } from './useManualSolver';

export { trafficRoute };
export const trafficLane: [Position, Position] = [trafficRoute.start_m, trafficRoute.end_m];

type TrafficRequest = { tx: Position; frequency_hz: number; tx_power_dbm: number; tx_pattern: 'iso' };
export type TrafficSample = {
  distance_m: number;
  time_s: number;
  position_m: [number, number, number];
  has_los: boolean;
  first_arrival_ns: number | null;
  incoherent_power_dbm: number | null;
  paths: RayPath[];
};
type TrafficResult = { engine: string; variant: string; seed: number; samples: TrafficSample[] };

export function useTraffic(tx: Position, frequencyHz: number, power: number | null, resetVersion: number) {
  const inputs = useMemo<TrafficRequest | null>(() => (
    power !== null && power >= -120 && power <= 100 && frequencyHz >= 1e9 && frequencyHz <= 100e9
      ? { tx, frequency_hz: frequencyHz, tx_power_dbm: power, tx_pattern: 'iso' }
      : null
  ), [tx, frequencyHz, power, resetVersion]);
  const solve = useManualSolver<TrafficRequest, TrafficResult>('/api/traffic/trace', inputs,
    'The trajectory trace did not complete. Check the local API and try again.');
  const result = solve.completed?.result;
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const sample = result?.samples[index];
  const next = result?.samples[index + 1];

  useEffect(() => {
    if (!playing || !result || !sample || !next) return;
    const timer = window.setTimeout(() => {
      setIndex(index + 1);
      if (index + 2 === result.samples.length) setPlaying(false);
    }, (next.time_s - sample.time_s) * 1000);
    return () => window.clearTimeout(timer);
  }, [index, next, playing, result, sample]);

  function seek(nextIndex: number) {
    setPlaying(false);
    setIndex(nextIndex);
  }

  function trace() {
    seek(0);
    return solve.trace();
  }

  function togglePlayback() {
    if (!result) return;
    if (!next) setIndex(0);
    setPlaying(!playing);
  }

  return { ...solve, trace, index, playing, seek, togglePlayback, sample, pause: () => setPlaying(false) };
}
