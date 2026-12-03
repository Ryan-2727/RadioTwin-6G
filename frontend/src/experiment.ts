import type { RayPath, RayTracingRequest } from './rayTracing';
import { axes, heightLimit, sceneSize, type Position } from './sceneModel';

export type ScanAxis = 'frequency_hz' | 'tx_height_m';
export type Scan = { axis: ScanAxis; start: number; end: number; points: number };
export type ExperimentConfig = {
  schema_version: 1;
  kind: 'experiment_config';
  scene: 'urban-intersection-v1';
  base: RayTracingRequest;
  scan: Scan;
};

export type LinkPoint = {
  engine: string;
  variant: string;
  seed: number;
  path_samples: number;
  incoherent_power_dbm: number | null;
  paths: RayPath[];
};
export type ExperimentResult = {
  schema_version: 1;
  kind: 'experiment_result';
  mode: 'ray_traced';
  id: string;
  started_at: string;
  elapsed_ms: number;
  configuration: ExperimentConfig;
  points: (LinkPoint & { value: number })[];
};

export const scanUnit = { frequency_hz: 'GHz', tx_height_m: 'm' };
export const scanTitle = { frequency_hz: 'Carrier frequency', tx_height_m: 'TX height' };
export const metrics = [
  { title: 'Incoherent path power', unit: 'dBm', color: '#58dbe9', step: 5,
    value: (point: LinkPoint) => point.incoherent_power_dbm },
  { title: 'First arrival delay', unit: 'ns', color: '#ffbb73', step: 10,
    value: (point: LinkPoint) => point.paths[0]?.delay_ns ?? null },
];

export function inRange(value: unknown, min: number, max: number): value is number {
  return typeof value === 'number' && Number.isFinite(value) && value >= min && value <= max;
}

export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function validPosition(value: unknown): value is Position {
  const half = sceneSize / 2;
  return isRecord(value) && axes.every((axis) => axis === 'z'
    ? inRange(value.z, 0, heightLimit) && value.z > 0
    : inRange(value[axis], -half, half));
}

export function validBase(value: unknown): value is RayTracingRequest {
  return isRecord(value) && validPosition(value.tx) && validPosition(value.rx)
    && inRange(value.frequency_hz, 1e9, 100e9) && inRange(value.tx_power_dbm, -120, 100)
    && (value.tx_pattern === 'iso' || value.tx_pattern === 'dipole');
}

export function makeConfig(base: RayTracingRequest, scan: Scan): ExperimentConfig {
  return { schema_version: 1, kind: 'experiment_config', scene: 'urban-intersection-v1', base, scan };
}

export function validConfig(value: unknown): value is ExperimentConfig {
  if (!isRecord(value) || value.schema_version !== 1 || value.kind !== 'experiment_config'
    || value.scene !== 'urban-intersection-v1' || !validBase(value.base) || !isRecord(value.scan)) return false;
  const { axis, start, end, points } = value.scan;
  if (!inRange(points, 2, 12) || !Number.isInteger(points)) return false;
  const [min, max] = axis === 'frequency_hz' ? [1e9, 100e9] : [0, heightLimit];
  if ((axis !== 'frequency_hz' && axis !== 'tx_height_m') || !inRange(start, min, max)
    || !inRange(end, min, max) || start <= 0 || start >= end) return false;
  const values = scanValues({ start, end, points });
  return values.every((point, i) => i === 0 || point > values[i - 1]);
}

export function scanValues({ start, end, points }: Pick<Scan, 'start' | 'end' | 'points'>) {
  return Array.from({ length: points }, (_, i) => i === points - 1 ? end : start + (end - start) * (i / (points - 1)));
}

export function scanInputs({ base, scan }: ExperimentConfig, value: number): RayTracingRequest {
  return scan.axis === 'frequency_hz' ? { ...base, frequency_hz: value } : { ...base, tx: { ...base.tx, z: value } };
}

export function displayValue(value: number, axis: ScanAxis) {
  return axis === 'frequency_hz' ? value / 1e9 : value;
}

export function downloadFile(filename: string, content: string | Blob, type: string) {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 0);
}

export function resultCsv(result: ExperimentResult) {
  const { configuration, points } = result;
  const header = ['experiment_id', 'source_mode', 'scene', 'scan_axis', 'tx_x_m', 'tx_y_m', 'tx_z_m',
    'rx_x_m', 'rx_y_m', 'rx_z_m', 'frequency_hz', 'tx_power_dbm', 'tx_pattern',
    'incoherent_power_dbm', 'first_arrival_ns', 'path_count', 'engine', 'variant', 'seed', 'path_samples'];
  const quoted = (value: number | string | null) => typeof value === 'string'
    ? `"${value.replaceAll('"', '""')}"` : value ?? '';
  const rows = points.map((point) => {
    const { tx, rx, frequency_hz, tx_power_dbm, tx_pattern } = scanInputs(configuration, point.value);
    return [result.id, result.mode, configuration.scene, configuration.scan.axis, tx.x, tx.y, tx.z, rx.x, rx.y, rx.z,
      frequency_hz, tx_power_dbm, tx_pattern, ...metrics.map((metric) => metric.value(point)), point.paths.length,
      point.engine, point.variant, point.seed, point.path_samples].map(quoted).join(',');
  });
  return [header.join(','), ...rows, ''].join('\r\n');
}
