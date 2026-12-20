import { useState } from 'react';
import { isRecord } from './experiment';
import { RoadJointMap } from './RoadJointMap';
import { RoadJointSnr } from './RoadJointSnr';

const options = ['baseline', 'comparison'] as const;
const roadScenes = ['west-oakland-osm-2016', 'urban-eastbound', 'free-space-road', 'osm-road-corridor'] as const;
export type RoadSite = typeof options[number];
type RoadScene = typeof roadScenes[number];
type Summary = { covered: number; samples: number; target_hits: number; target_trials: number; total_outage_s: number };
type Candidate = { range_m: number; velocity_m_s: number };
type Target = { name: string; range_m: number; radial_velocity_m_s: number; direct_visible: boolean;
  position_m?: unknown;
  matched_candidate_index: number | null; range_error_m: number | null; velocity_error_m_s: number | null };
type Snapshot = { snr_db: number | null; sensing: { targets: Target[]; detections: Candidate[] } };
type Sample = Record<RoadSite, Snapshot> & { time_s: number; vehicle_position_m: [number, number, number] };
export type RoadJointRecord = Record<RoadSite, Summary> & {
  kind: 'research_road_joint'; id: string; scene_id: RoadScene;
  axes: string; source_sha256: string;
  configuration: { dataset_id?: unknown; stations_m?: unknown; baseline_site_index?: unknown; comparison_site_index?: unknown };
  communication: { mode: 'analytic' | 'ray_traced'; coverage_threshold_db: number; carrier_hz: number; backend: string };
  sensing: { waveform: { carrier_hz: number } }; samples: Sample[];
};

const finite = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value);
const positive = (value: unknown): value is number => finite(value) && value > 0;
const hash = (value: unknown): value is string => typeof value === 'string' && /^[a-f0-9]{64}$/.test(value);
const close = (a: number, b: number) => Math.abs(a - b) <= 1e-7;

function validSnapshot(value: unknown): value is Snapshot {
  if (!isRecord(value) || !(value.snr_db === null || finite(value.snr_db)) || !isRecord(value.sensing)) return false;
  const { detections, targets, unmatched_candidates } = value.sensing;
  if (!Array.isArray(detections) || !Array.isArray(targets) || targets.length !== 2
    || !detections.every((item) => isRecord(item) && finite(item.range_m) && finite(item.velocity_m_s))) return false;
  const used = new Set<number>();
  const valid = targets.every((target, index) => {
    if (!isRecord(target) || target.name !== (index === 0 ? 'vehicle' : 'parked')
      || !positive(target.range_m) || !finite(target.radial_velocity_m_s) || typeof target.direct_visible !== 'boolean') return false;
    const ref = target.matched_candidate_index;
    if (ref === null) return target.range_error_m === null && target.velocity_error_m_s === null;
    if (!target.direct_visible || !finite(ref) || !Number.isSafeInteger(ref) || ref < 0 || ref >= detections.length
      || used.has(ref) || !finite(target.range_error_m) || !finite(target.velocity_error_m_s)) return false;
    used.add(ref);
    return close(target.range_error_m, detections[ref].range_m - target.range_m)
      && close(target.velocity_error_m_s, detections[ref].velocity_m_s - target.radial_velocity_m_s);
  });
  return valid && unmatched_candidates === detections.length - used.size;
}

export function validRoadJointRecord(value: unknown): value is RoadJointRecord {
  if (!isRecord(value) || value.kind !== 'research_road_joint' || value.schema_version !== 1 || !hash(value.id)
    || value.axes !== 'east,north,up in metres' || !roadScenes.some((id) => id === value.scene_id)
    || !isRecord(value.configuration) || value.configuration.scene_id !== value.scene_id
    || (value.scene_id === 'osm-road-corridor' && typeof value.configuration.dataset_id !== 'string')
    || !hash(value.source_sha256) || !hash(value.deployment_sha256)
    || !isRecord(value.communication)
    || value.communication.mode !== (value.scene_id === 'free-space-road' ? 'analytic' : 'ray_traced')
    || value.communication.carrier_hz !== 3e9 || !finite(value.communication.coverage_threshold_db)
    || typeof value.communication.backend !== 'string' || !isRecord(value.sensing) || value.sensing.mode !== 'analytic'
    || !isRecord(value.sensing.waveform) || value.sensing.waveform.carrier_hz !== 24e9
    || !Array.isArray(value.samples) || value.samples.length < 2) return false;
  const samples: unknown[] = value.samples;
  const threshold = value.communication.coverage_threshold_db;
  let previousTime = -1;
  const rows: Sample[] = [];
  for (const sample of samples) {
    if (!isRecord(sample) || !finite(sample.time_s) || sample.time_s < 0 || sample.time_s <= previousTime
      || !Array.isArray(sample.vehicle_position_m) || sample.vehicle_position_m.length !== 3
      || !sample.vehicle_position_m.every(finite) || !validSnapshot(sample.baseline) || !validSnapshot(sample.comparison)) return false;
    previousTime = sample.time_s;
    rows.push(sample as Sample);
  }
  return options.every((key) => {
    const summary = value[key];
    if (!isRecord(summary) || !finite(summary.total_outage_s)) return false;
    const targets = rows.flatMap((row) => row[key].sensing.targets);
    const covered = rows.map((row) => (row[key].snr_db ?? -Infinity) >= threshold);
    const outage = rows.slice(1).reduce((total, row, index) => total + (covered[index] ? 0 : row.time_s - rows[index].time_s), 0);
    return summary.samples === rows.length && summary.covered === covered.filter(Boolean).length
      && summary.target_trials === targets.length && summary.target_hits === targets.filter((target) => target.matched_candidate_index !== null).length
      && close(summary.total_outage_s, outage);
  });
}

export function RoadJointReview({ result }: { result: RoadJointRecord }) {
  const [index, setIndex] = useState(0);
  const [site, setSite] = useState<RoadSite>('baseline');
  const sample = result.samples[index];
  const labels = { baseline: 'Baseline site', comparison: 'Comparison site' };
  const freeSpace = result.communication.mode === 'analytic';
  const number = (value: number | null) => value === null ? '—' : value.toFixed(2);
  return <>
    <p className="model-note">{result.scene_id === 'west-oakland-osm-2016'
      ? <>Historical West Oakland map · <a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a></>
      : result.scene_id === 'osm-road-corridor'
      ? <>Mapped road corridor · <a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a></>
      : freeSpace ? 'Analytic free-space case'
      : 'RadioTwin-6G procedural intersection'}</p>
    <p className="model-note">{result.communication.carrier_hz / 1e9} GHz {freeSpace ? 'free-space' : 'ray-traced'} communication · {result.sensing.waveform.carrier_hz / 1e9} GHz analytic sensing</p>
    <div className="ray-table-scroll" tabIndex={0} aria-label="Scrollable site summary">
      <table className="ray-table road-review-table" aria-label="Road site summary">
        <thead><tr><th scope="col">Site</th><th scope="col">Covered samples</th><th scope="col">Target hits</th><th scope="col">Outage (s)</th></tr></thead>
        <tbody>{options.map((key) => <tr key={key}><th scope="row">{labels[key]}</th>
          <td>{result[key].covered}/{result[key].samples}</td><td>{result[key].target_hits}/{result[key].target_trials}</td>
          <td>{number(result[key].total_outage_s)}</td></tr>)}</tbody>
      </table>
    </div>
    <div className="ray-actions experiment-controls">
      <label>Road sample<input type="range" min={0} max={result.samples.length - 1} value={index}
        onChange={(event) => setIndex(event.target.valueAsNumber)} /></label>
      <label>Site focus<select value={site} onChange={(event) => setSite(event.target.value === 'comparison' ? 'comparison' : 'baseline')}>
        {options.map((key) => <option key={key} value={key}>{labels[key]}</option>)}
      </select></label>
    </div>
    <p className="model-note">Sample {index + 1}/{result.samples.length} · {number(sample.time_s)} s · E/N/U {sample.vehicle_position_m.map(number).join(' / ')} m</p>
    <div className="road-review-plots">
      <RoadJointMap result={result} site={site} index={index} onSelect={setIndex} />
      <RoadJointSnr result={result} index={index} />
    </div>
    <div className="ray-table-scroll" tabIndex={0} aria-label="Scrollable target sample table">
      <table className="ray-table road-review-table" aria-label="Paired road sample">
        <thead><tr><th scope="col">Site</th><th scope="col">SNR (dB)</th><th scope="col">Target</th>
          <th scope="col">Range (m)</th><th scope="col">Radial velocity (m/s)</th><th scope="col">Detection</th></tr></thead>
        <tbody>{options.flatMap((key) => sample[key].sensing.targets.map((target) => <tr key={`${key}-${target.name}`}>
          <th scope="row">{labels[key]}</th><td>{number(sample[key].snr_db)}</td><td>{target.name}</td>
          <td>{number(target.range_m)}</td><td>{number(target.radial_velocity_m_s)}</td>
          <td>{!target.direct_visible ? 'Blocked' : target.matched_candidate_index === null ? 'Miss' : 'Hit'}</td></tr>))}</tbody>
      </table>
    </div>
  </>;
}
