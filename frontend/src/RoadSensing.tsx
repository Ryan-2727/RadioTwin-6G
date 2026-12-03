import { Activity, Download, MapPin, Pause, Play, RotateCcw } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { downloadFile } from './experiment';
import { RangeDoppler, type Spectrum } from './OfdmSensing';
import { fromTuple, type RoadScene } from './sceneModel';
import type { RayPath } from './rayTracing';
import route from '@scenes/trafficRoute.json';
import { useManualSolver } from './useManualSolver';

const conditions = [
  ['clean', 'No clutter'], ['clutter', 'Static clutter'], ['suppressed', 'Zero-Doppler suppression'], ['mti', 'Complex MTI'],
] as const;
type Condition = typeof conditions[number][0];
type Comparison = Spectrum & {
  detections: { range_index: number; velocity_index: number; range_m: number; velocity_m_s: number }[];
  vehicle_truth_bin_hit: boolean;
  zero_doppler_power_fraction: number;
};
type Inputs = { sample_index: number; echo_snr_db: number; include_mti: true; clutter_source: 'analytic' | 'rt' };
type RoadEcho = {
  position_m: [number, number, number]; range_m: number; radial_velocity_m_s: number; round_trip_delay_s: number;
  direct_visible: boolean; intersected_building: number | null; echo_power_db_re_reference: number | null;
};
type Trajectory = {
  mode: 'analytic';
  samples: { time_s: number; vehicle: RoadEcho; zero_doppler_blind: boolean }[];
  static_scatterers: RoadEcho[];
};
type RoadResult = {
  mode: 'analytic' | 'ray_traced';
  time_s: number;
  vehicle: RoadEcho;
  static_scatterers: RoadEcho[];
  comparisons: Record<Condition, Comparison>;
  rt_clutter?: { paths: RayPath[] };
};

const { start_m: start, end_m: end, default_tx_m: radar, sample_spacing_m: spacing, speed_m_s: speed } = route;
const distance = Math.hypot(end.x - start.x, end.y - start.y, end.z - start.z);
const lastIndex = Math.floor(distance / spacing);
const format = (value: number) => value.toFixed(2);

function RouteSummary({ trajectory, index, seek }: {
  trajectory: Trajectory; index: number; seek: (index: number) => void;
}) {
  const sample = trajectory.samples[index];
  const blocked = trajectory.samples.filter(({ vehicle }) => !vehicle.direct_visible).length;
  const blind = trajectory.samples.filter(({ zero_doppler_blind }) => zero_doppler_blind).length;
  return <section className="road-summary" aria-label="Road trajectory summary">
    <h3>Route visibility and zero-Doppler bins</h3>
    <div className="road-tracks" role="group" aria-label="Select route sample">
      {trajectory.samples.map(({ vehicle, zero_doppler_blind }, item) => (
        <button key={item} type="button" aria-current={item === index ? 'step' : undefined}
          aria-label={`Sample ${item + 1}, X ${vehicle.position_m[0]} m, ${vehicle.direct_visible ? 'visible' : 'blocked'}${zero_doppler_blind ? ', zero-Doppler bin' : ''}`}
          title={`X ${vehicle.position_m[0]} m · ${format(vehicle.radial_velocity_m_s)} m/s`}
          onClick={() => seek(item)}>
          <span className={vehicle.direct_visible ? 'visible-track' : 'blocked-track'} />
          <span className={zero_doppler_blind ? 'blind-track' : ''} />
        </button>
      ))}
    </div>
    <p className="road-track-key"><span className="road-blocked">{blocked} blocked</span>
      <span className="vehicle-legend">{blind} in zero-Doppler bin</span>
      <span>{trajectory.samples.length} samples · Analytic geometry</span></p>
    {sample && <p className="ofdm-hint">Current sample · {format(sample.vehicle.range_m)} m ·
      {' '}{format(sample.vehicle.radial_velocity_m_s)} m/s · {sample.vehicle.direct_visible ? 'LoS' : 'Occluded'}
      {sample.zero_doppler_blind && ' · Zero-Doppler blind bin'}</p>}
  </section>;
}

export function RoadSensing({ active, rtReady, onScene }: {
  active: boolean; rtReady: boolean; onScene: (scene: RoadScene) => void;
}) {
  const [index, setIndex] = useState(14);
  const [snr, setSnr] = useState('-16');
  const [condition, setCondition] = useState<Condition>('clutter');
  const [clutterSource, setClutterSource] = useState<Inputs['clutter_source']>('analytic');
  const [trajectory, setTrajectory] = useState<Trajectory | null>(null);
  const [trajectoryError, setTrajectoryError] = useState(false);
  const [playing, setPlaying] = useState(false);
  const fraction = index * spacing / distance;
  const sample = trajectory?.samples[index];
  const position = useMemo(() => sample ? fromTuple(sample.vehicle.position_m) : ({
    x: start.x + (end.x - start.x) * fraction, y: start.y + (end.y - start.y) * fraction,
    z: start.z + (end.z - start.z) * fraction,
  }), [fraction, sample]);
  const inputs = useMemo<Inputs>(() => ({ sample_index: index, echo_snr_db: Number(snr),
    include_mti: true, clutter_source: clutterSource }), [index, snr, clutterSource]);
  const solve = useManualSolver<Inputs, RoadResult>('/api/isac/ofdm/road', inputs, 'Could not run road sensing. Check the local API and retry.');
  const result = solve.completed?.result;
  const comparison = result?.comparisons[condition];
  const vehicle = result?.vehicle;

  useEffect(() => {
    if (!active || trajectory || trajectoryError) return;
    const controller = new AbortController();
    void fetch('/api/isac/ofdm/road/trajectory', { signal: controller.signal }).then(async (response) => {
      if (!response.ok) throw new Error();
      setTrajectory(await response.json());
    }).catch(() => { if (!controller.signal.aborted) setTrajectoryError(true); });
    return () => controller.abort();
  }, [active, trajectory, trajectoryError]);

  useEffect(() => {
    if (!active) return;
    const scatterers = clutterSource === 'rt'
      ? (result?.rt_clutter?.paths ?? []).flatMap((path) => path.vertices_m.slice(1, -1)).map(fromTuple)
      : (trajectory?.static_scatterers ?? []).filter((echo) => echo.direct_visible).map((echo) => fromTuple(echo.position_m));
    onScene({ positions: { tx: radar, rx: position }, visible: sample?.vehicle.direct_visible, scatterers });
  }, [active, clutterSource, onScene, position, result, sample, trajectory]);

  useEffect(() => {
    if (!active) {
      if (playing) setPlaying(false);
      return;
    }
    if (!playing || !trajectory || index >= lastIndex) return;
    const timer = window.setTimeout(() => {
      setIndex(index + 1);
      if (index + 1 === lastIndex) setPlaying(false);
    }, 1000 * spacing / speed);
    return () => window.clearTimeout(timer);
  }, [active, index, playing, trajectory]);

  function seek(next: number) {
    setPlaying(false);
    setIndex(next);
  }

  return <div className="ofdm-workbench road-workbench">
    <section className="panel" aria-labelledby="road-settings-title">
      <header className="panel-head"><h2 id="road-settings-title"><MapPin /> Road snapshot</h2></header>
      <form className="ofdm-form" onSubmit={(event) => { event.preventDefault(); setPlaying(false); void solve.trace(); }}>
        <fieldset disabled={solve.pending}>
          <label>Vehicle sample
            <input type="range" aria-label="Vehicle sample" min={0} max={lastIndex} step={1} value={index}
              onChange={(event) => seek(Number(event.target.value))} />
          </label>
          <p className="ofdm-hint" data-testid="road-sample-label">Sample {index + 1} / {lastIndex + 1} · {format(index * spacing / speed)} s · X {position.x} m</p>
          <div className="road-playback">
            <button type="button" className="reset-button" disabled={!trajectory} onClick={() => {
              if (index === lastIndex) setIndex(0);
              setPlaying(!playing);
            }}>{playing ? <Pause size={15} /> : <Play size={15} />}{playing ? 'Pause route' : 'Play route'}</button>
            <button type="button" className="reset-button" onClick={() => seek(0)}><RotateCcw size={15} /> Route start</button>
          </div>
          <label>Echo SNR at 40 m (dB)<input type="number" min={-20} max={40} step="any" required
            value={snr} onChange={(event) => setSnr(event.target.value)} /></label>
          <label>Clutter source<select value={clutterSource}
            onChange={(event) => setClutterSource(event.target.value as Inputs['clutter_source'])}>
            <option value="analytic">Analytic point scatterers</option>
            <option value="rt" disabled={!rtReady}>RT static reflections</option>
          </select></label>
          <button className="apply-button" type="submit" disabled={clutterSource === 'rt' && !rtReady}>
            {solve.pending ? 'Running…' : 'Compare clutter conditions'}</button>
        </fieldset>
        <p className="propagation-note">Eastbound at {speed} m/s. Playback previews the geometry at each sample.</p>
        {trajectoryError && <button className="reset-button" type="button" onClick={() => setTrajectoryError(false)}>
          Retry loading route</button>}
      </form>
    </section>

    <section className="panel" aria-labelledby="road-results-title">
      <header className="panel-head">
        <h2 id="road-results-title"><Activity /> Road sensing comparison</h2>
        <span role="status" className="solver-status" data-ready={Boolean(result)}>
          {solve.pending ? 'Computing' : result ? (result.mode === 'ray_traced' ? 'RT clutter' : 'Simulated')
            : solve.stale ? 'Inputs changed' : solve.error ? 'Failed' : 'Ready'}
        </span>
      </header>
      <div className="ofdm-output">
        {solve.error && <p className="form-error" role="alert">{solve.error}</p>}
        {trajectory && <RouteSummary trajectory={trajectory} index={index} seek={seek} />}
        {result && comparison && vehicle ? <>
          <dl className="traffic-readout joint-readout" aria-label="Vehicle geometry">
            <div><dt>True range</dt><dd>{format(vehicle.range_m)} m</dd></div>
            <div><dt>True radial velocity</dt><dd>{format(vehicle.radial_velocity_m_s)} m/s</dd></div>
            <div><dt>Round-trip delay</dt><dd>{format(vehicle.round_trip_delay_s * 1e9)} ns</dd></div>
            <div><dt>Direct visibility</dt><dd>{vehicle.direct_visible ? 'Visible' : `Blocked · B${vehicle.intersected_building}`}</dd></div>
          </dl>
          <div className="view-switch road-switch" role="group" aria-label="Clutter condition">
            {conditions.map(([key, label]) => <button key={key} type="button" aria-pressed={condition === key}
              onClick={() => setCondition(key)}>{label}</button>)}
          </div>
          <RangeDoppler result={comparison} peaks={comparison.detections} referenceLabel="Shared peak"
            description={`${comparison.detections.length} detector candidates in the selected condition.`} />
          <div className="ray-table-scroll">
            <table className="ray-table joint-detections" aria-label="Clutter comparison">
              <thead><tr><th scope="col">Condition</th><th scope="col">Candidates</th><th scope="col">Vehicle bin</th>
                <th scope="col">Zero-Doppler power</th></tr></thead>
              <tbody>{conditions.map(([key, label]) => {
                const item = result.comparisons[key];
                return <tr key={key}><th scope="row">{label}</th><td>{item.detections.length}</td>
                  <td>{!vehicle.direct_visible ? 'Blocked' : item.vehicle_truth_bin_hit ? 'Hit' : 'Miss'}</td>
                  <td>{format(100 * item.zero_doppler_power_fraction)}%</td></tr>;
              })}</tbody>
            </table>
          </div>
          <div className="ofdm-export">
            <p className="ofdm-hint">All conditions use the same noise and color scale.</p>
            <button type="button" className="reset-button" onClick={() =>
              downloadFile('radiotwin-road-sensing.json', JSON.stringify(result, null, 2), 'application/json')}>
              <Download size={15} /> Export road JSON
            </button>
          </div>
        </> : <div className="ofdm-empty"><Activity size={24} aria-hidden="true" />
          <p>Compare the direct vehicle echo with static clutter and zero-Doppler suppression.</p>
        </div>}
        <p className="propagation-note">Quasi-static geometric simulation. Zero-Doppler suppression also removes vehicle returns in the zero bin.</p>
      </div>
    </section>
  </div>;
}
