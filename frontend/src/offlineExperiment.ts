import { inRange, isRecord, scanInputs, scanValues, validConfig,
  type ExperimentConfig, type ExperimentResult, type LinkPoint } from './experiment';
import type { RayTracingRequest } from './rayTracing';
import { heightLimit, sceneSize } from './sceneModel';

const speedOfLight = 299_792_458;
const finite = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value);
const position = ({ x, y, z }: RayTracingRequest['tx']) => [x, y, z];
const distance = (a: number[], b: number[]) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
const sceneBound = sceneSize / 2 + 0.005;

function consistentPoint(point: unknown, expected: number, config: ExperimentConfig): point is LinkPoint & { value: number } {
  if (!isRecord(point) || !finite(point.value)
    || Math.abs(point.value - expected) > 4 * Number.EPSILON * Math.abs(expected)
    || typeof point.engine !== 'string' || !/^Sionna RT \d+\.\d+\.\d+$/.test(point.engine)
    || typeof point.variant !== 'string' || !/^(cuda|llvm)_ad_mono_polarized$/.test(point.variant)
    || !Number.isSafeInteger(point.seed) || point.seed !== 42 || point.path_samples !== 32_768
    || !Array.isArray(point.paths)) return false;

  const { tx, rx, tx_power_dbm } = scanInputs(config, point.value);
  const origin = position(tx);
  const destination = position(rx);
  if (distance(origin, destination) < 1) return false;
  let linearGain = 0;
  let previousDelay = 0;
  for (const path of point.paths) {
    if (!isRecord(path) || (path.kind !== 'Direct' && path.kind !== 'Reflection')
      || !finite(path.delay_ns) || path.delay_ns <= 0 || path.delay_ns < previousDelay
      || !finite(path.cir_real) || !finite(path.cir_imag) || !Array.isArray(path.vertices_m)
      || path.vertices_m.length !== (path.kind === 'Direct' ? 2 : 3)) return false;
    const vertices = path.vertices_m;
    if (!vertices.every((vertex) => Array.isArray(vertex) && vertex.length === 3
      && inRange(vertex[0], -sceneBound, sceneBound) && inRange(vertex[1], -sceneBound, sceneBound)
      && inRange(vertex[2], -0.005, heightLimit + 0.005))
      || distance(vertices[0], origin) > 0.005 || distance(vertices.at(-1), destination) > 0.005) return false;
    const pathLength = vertices.slice(1).reduce((length, vertex, i) => length + distance(vertex, vertices[i]), 0);
    if (Math.abs(path.delay_ns - (1e9 * pathLength) / speedOfLight) > 0.02) return false;
    const gain = path.cir_real ** 2 + path.cir_imag ** 2;
    if (!Number.isFinite(gain) || (gain === 0 ? path.gain_db !== null
      : !finite(path.gain_db) || Math.abs(path.gain_db - 10 * Math.log10(gain)) > 0.02)) return false;
    linearGain += gain;
    previousDelay = path.delay_ns;
  }
  return Number.isFinite(linearGain) && (linearGain === 0 ? point.incoherent_power_dbm === null
    : finite(point.incoherent_power_dbm) && Math.abs(point.incoherent_power_dbm - (tx_power_dbm + 10 * Math.log10(linearGain))) <= 0.02);
}

export function validExperimentResult(result: unknown): result is ExperimentResult {
  if (!isRecord(result) || result.schema_version !== 1 || result.kind !== 'experiment_result'
    || result.mode !== 'ray_traced' || typeof result.id !== 'string'
    || !/^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/.test(result.id)
    || typeof result.started_at !== 'string' || !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$/.test(result.started_at)
    || !Number.isFinite(Date.parse(result.started_at)) || !inRange(result.elapsed_ms, 0, Number.MAX_SAFE_INTEGER)
    || !validConfig(result.configuration) || !Array.isArray(result.points)) return false;
  const { configuration, points } = result;
  const expected = scanValues(configuration.scan);
  const first = points[0];
  return points.length === expected.length && points.every((point, i) => consistentPoint(point, expected[i], configuration)
    && point.engine === first.engine && point.variant === first.variant);
}
