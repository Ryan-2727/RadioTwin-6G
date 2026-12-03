import { Activity, Download, MapPin } from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { downloadFile } from './experiment';
import { RangeDoppler, type Spectrum } from './OfdmSensing';
import { buildings, sceneSize, type Position } from './sceneModel';
import route from './trafficRoute.json';
import { useManualSolver } from './useManualSolver';

const conditions = [
  ['clean', 'No clutter'], ['clutter', 'Static clutter'], ['suppressed', 'Zero-Doppler suppression'],
] as const;
type Condition = typeof conditions[number][0];
type Comparison = Spectrum & {
  detections: { range_index: number; velocity_index: number; range_m: number; velocity_m_s: number }[];
  vehicle_truth_bin_hit: boolean;
  zero_doppler_power_fraction: number;
};
type Inputs = { sample_index: number; echo_snr_db: number };
type RoadResult = {
  time_s: number;
  vehicle: {
    range_m: number; radial_velocity_m_s: number; round_trip_delay_s: number;
    direct_visible: boolean; intersected_building: number | null; echo_power_db_re_reference: number | null;
  };
  static_scatterers: { position_m: [number, number, number]; direct_visible: boolean }[];
  comparisons: Record<Condition, Comparison>;
};

const { start_m: start, end_m: end, default_tx_m: radar, sample_spacing_m: spacing, speed_m_s: speed } = route;
const distance = Math.hypot(end.x - start.x, end.y - start.y, end.z - start.z);
const lastIndex = Math.floor(distance / spacing);
const format = (value: number) => value.toFixed(2);

function RoadMap({ position, visible, scatterers }: {
  position: Position; visible: boolean | undefined; scatterers?: RoadResult['static_scatterers'];
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const context = canvas.current?.getContext('2d');
    if (!context) return;
    const width = context.canvas.width;
    const scale = width / sceneSize;
    const x = (value: number) => width / 2 + value * scale;
    const y = (value: number) => width / 2 - value * scale;
    context.fillStyle = '#0e1722';
    context.fillRect(0, 0, width, width);
    context.fillStyle = '#2b4051';
    for (const [cx, cy, w, h] of buildings) {
      context.fillRect(x(cx - w / 2), y(cy + h / 2), w * scale, h * scale);
    }
    function line(from: Position, to: Position, color: string, dash: number[]) {
      context!.strokeStyle = color;
      context!.setLineDash(dash);
      context!.lineWidth = 2;
      context!.beginPath();
      context!.moveTo(x(from.x), y(from.y));
      context!.lineTo(x(to.x), y(to.y));
      context!.stroke();
    }
    line(start, end, '#728998', [6, 5]);
    if (visible !== undefined) line(radar, position, visible ? '#58dbe9' : '#ed8b81', visible ? [] : [4, 4]);
    context.fillStyle = '#d4b5ee';
    for (const { position_m: [xM, yM], direct_visible } of scatterers ?? []) {
      if (direct_visible) context.fillRect(x(xM) - 3, y(yM) - 3, 6, 6);
    }
    for (const [point, color] of [[radar, '#58dbe9'], [position, '#ffbb73']] as const) {
      context.beginPath();
      context.fillStyle = color;
      context.arc(x(point.x), y(point.y), 5, 0, 2 * Math.PI);
      context.fill();
    }
  }, [position, visible, scatterers]);

  return <figure className="road-map">
    <canvas ref={canvas} width={300} height={300} role="img"
      aria-label={`Top-down road geometry. Radar at X ${radar.x}, Y ${radar.y} m. Vehicle at X ${position.x}, Y ${position.y} m.`} />
    <figcaption><span className="road-map-radar">Radar</span><span className="vehicle-legend">Vehicle</span>
      {scatterers && <span className="road-map-clutter">Clutter</span>}<span>↑ North</span></figcaption>
  </figure>;
}

export function RoadSensing() {
  const [index, setIndex] = useState(14);
  const [snr, setSnr] = useState('-16');
  const [condition, setCondition] = useState<Condition>('clutter');
  const fraction = index * spacing / distance;
  const position = useMemo(() => ({
    x: start.x + (end.x - start.x) * fraction, y: start.y + (end.y - start.y) * fraction,
    z: start.z + (end.z - start.z) * fraction,
  }), [fraction]);
  const inputs = useMemo(() => ({ sample_index: index, echo_snr_db: Number(snr) }), [index, snr]);
  const solve = useManualSolver<Inputs, RoadResult>('/api/isac/ofdm/road', inputs, 'Could not run road sensing. Check the local API and retry.');
  const result = solve.completed?.result;
  const comparison = result?.comparisons[condition];
  const vehicle = result?.vehicle;

  return <div className="ofdm-workbench road-workbench">
    <section className="panel" aria-labelledby="road-settings-title">
      <header className="panel-head"><h2 id="road-settings-title"><MapPin /> Road snapshot</h2></header>
      <form className="ofdm-form" onSubmit={(event) => { event.preventDefault(); void solve.trace(); }}>
        <fieldset disabled={solve.pending}>
          <label>Vehicle sample
            <input type="range" aria-label="Vehicle sample" min={0} max={lastIndex} step={1} value={index}
              onChange={(event) => setIndex(Number(event.target.value))} />
          </label>
          <p className="ofdm-hint">Sample {index + 1} / {lastIndex + 1} · {format(index * spacing / speed)} s · X {position.x} m</p>
          <label>Echo SNR at 40 m (dB)<input type="number" min={-20} max={40} step="any" required
            value={snr} onChange={(event) => setSnr(event.target.value)} /></label>
          <button className="apply-button" type="submit">{solve.pending ? 'Running…' : 'Compare clutter conditions'}</button>
        </fieldset>
        <RoadMap position={position} visible={vehicle?.direct_visible} scatterers={result?.static_scatterers} />
        <p className="propagation-note">Eastbound at {speed} m/s. Building visibility is evaluated in 3D.</p>
      </form>
    </section>

    <section className="panel" aria-labelledby="road-results-title">
      <header className="panel-head">
        <h2 id="road-results-title"><Activity /> Road sensing comparison</h2>
        <span role="status" className="solver-status" data-ready={Boolean(result)}>
          {solve.pending ? 'Computing' : result ? 'Simulated' : solve.stale ? 'Inputs changed' : solve.error ? 'Failed' : 'Ready'}
        </span>
      </header>
      <div className="ofdm-output">
        {solve.error && <p className="form-error" role="alert">{solve.error}</p>}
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
