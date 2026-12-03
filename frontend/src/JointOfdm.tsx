import { Activity, Crosshair, Download } from 'lucide-react';
import { useMemo, useState } from 'react';
import { downloadFile } from './experiment';
import { RangeDoppler, type Spectrum } from './OfdmSensing';
import { useManualSolver } from './useManualSolver';

type Target = { range_m: number; velocity_m_s: number; echo_db: number };
type Inputs = { targets: Target[]; echo_snr_db: number; pfa: number; eb_n0_db: number | null };
type JointResult = Spectrum & {
  configuration: Inputs & { subcarriers: number; symbols: number };
  metadata: { seed: number; frame_bits_sha256: string };
  cfar: { training_cells: number; threshold_crossings: number };
  detections: Array<{ range_index: number; velocity_index: number; range_m: number; velocity_m_s: number;
    relative_power_db: number; above_threshold_db: number }>;
  communication: { bit_count: number; bit_errors: number; ber: number; theoretical_ber: number };
};

const defaults = [
  { range_m: '78.071', velocity_m_s: '-11.711', echo_db: '0' },
  { range_m: '156.142', velocity_m_s: '16.395', echo_db: '-12' },
  { range_m: '48.794', velocity_m_s: '7.026', echo_db: '-6' },
  { range_m: '214.695', velocity_m_s: '-21.079', echo_db: '-10' },
];
const fields = [
  { key: 'range_m', label: 'Range (m)', min: 1, max: 250 },
  { key: 'velocity_m_s', label: 'Velocity (m/s)', min: -30, max: 30 },
  { key: 'echo_db', label: 'Echo level (dB)', min: -30, max: 0 },
] as const;

export function JointOfdm() {
  const [targets, setTargets] = useState(defaults);
  const [count, setCount] = useState(2);
  const [snr, setSnr] = useState('-12');
  const [pfa, setPfa] = useState('0.001');
  const [ebNo, setEbNo] = useState('4');
  const inputs = useMemo<Inputs>(() => ({
    targets: targets.slice(0, count).map((target) => ({
      range_m: Number(target.range_m), velocity_m_s: Number(target.velocity_m_s), echo_db: Number(target.echo_db),
    })),
    echo_snr_db: Number(snr), pfa: Number(pfa), eb_n0_db: ebNo === '' ? null : Number(ebNo),
  }), [targets, count, snr, pfa, ebNo]);
  const solve = useManualSolver<Inputs, JointResult>('/api/isac/ofdm/joint', inputs,
    'Could not run the joint experiment. Check that the API is running and retry.');
  const result = solve.completed?.result;
  const link = result?.communication;

  return (
    <div className="ofdm-workbench">
      <section className="panel" aria-labelledby="joint-input-title">
        <header className="panel-head"><h2 id="joint-input-title"><Crosshair /> Joint experiment setup</h2></header>
        <form className="ofdm-form" onSubmit={(event) => { event.preventDefault(); void solve.trace(); }}>
          <fieldset disabled={solve.pending}>
            <label>Targets<select aria-label="Targets" value={count} onChange={(event) => setCount(Number(event.target.value))}>
              <option value={0}>0 · Noise only</option>
              {[1, 2, 3, 4].map((total) => <option key={total} value={total}>{total}</option>)}
            </select></label>
            {targets.slice(0, count).map((target, index) => (
              <div className="joint-target" key={index} role="group" aria-label={`Target ${index + 1}`}>
                <h3>Target {index + 1}</h3>
                {fields.map(({ key, label, min, max }) => <label key={key}>{label}
                  <input type="number" step="any" min={min} max={max} required value={target[key]}
                    onChange={(event) => setTargets(targets.map((item, row) =>
                      row === index ? { ...item, [key]: event.target.value } : item))} />
                </label>)}
              </div>
            ))}
            <p className="ofdm-hint">Positive velocity is approaching. Echo levels use a unit-power reference.</p>
            <label>Reference echo SNR (dB)<input type="number" step="any" min={-20} max={40} required
              value={snr} onChange={(event) => setSnr(event.target.value)} /></label>
            <label>Nominal CA-CFAR Pfa<select aria-label="Nominal CA-CFAR Pfa" value={pfa} onChange={(event) => setPfa(event.target.value)}>
              <option value="0.01">1%</option><option value="0.001">0.1%</option><option value="0.0001">0.01%</option>
            </select></label>
            <label>Communication Eb/N₀<select aria-label="Communication Eb/N₀" value={ebNo} onChange={(event) => setEbNo(event.target.value)}>
              <option value="">Noiseless</option>{[-4, -2, 0, 2, 4, 6, 8, 10].map((db) =>
                <option key={db} value={db}>{db} dB</option>)}
            </select></label>
            <button className="apply-button" type="submit">{solve.pending ? 'Running…' : 'Run joint experiment'}</button>
          </fieldset>
          <p className="ofdm-hint">24 GHz · 128 subcarriers · 256 OFDM symbols</p>
        </form>
      </section>
      <section className="panel" aria-labelledby="joint-output-title">
        <header className="panel-head">
          <h2 id="joint-output-title"><Activity /> Communication and sensing</h2>
          <span role="status" className="solver-status" data-ready={Boolean(result)}>
            {solve.pending ? 'Computing' : result ? 'Simulated' : solve.stale ? 'Inputs changed' : solve.error ? 'Failed' : 'Ready'}
          </span>
        </header>
        <div className="ofdm-output">
          {solve.error && <p className="form-error" role="alert">{solve.error}</p>}
          {result && link ? <>
            <dl className="traffic-readout joint-readout" aria-label="Communication link statistics">
              <div><dt>Bits decoded</dt><dd>{link.bit_count.toLocaleString('en-US')}</dd></div>
              <div><dt>Bit errors</dt><dd>{link.bit_errors.toLocaleString('en-US')}</dd></div>
              <div><dt>Simulated BER</dt><dd>{link.ber.toExponential(3)}</dd></div>
              <div><dt>Theoretical BER</dt><dd>{link.theoretical_ber.toExponential(3)}</dd></div>
            </dl>
            <RangeDoppler result={result} peaks={result.detections}
              description={`${result.detections.length} CA-CFAR candidate peaks.`} />
            <p className="ofdm-hint joint-count">{result.detections.length} candidate peaks · {result.cfar.threshold_crossings} threshold crossings</p>
            {result.detections.length > 0 && <div className="ray-table-scroll">
              <table className="ray-table joint-detections" aria-label="CA-CFAR detections">
                <thead><tr><th scope="col">Range (m)</th><th scope="col">Velocity (m/s)</th>
                  <th scope="col">Relative power (dB)</th><th scope="col">Above threshold (dB)</th></tr></thead>
                <tbody>{result.detections.map((peak) =>
                  <tr key={`${peak.velocity_index}-${peak.range_index}`}>
                    <td>{peak.range_m.toFixed(2)}</td><td>{peak.velocity_m_s.toFixed(2)}</td>
                    <td>{peak.relative_power_db.toFixed(2)}</td><td>{peak.above_threshold_db.toFixed(2)}</td>
                  </tr>)}</tbody>
              </table>
            </div>}
            <div className="ofdm-export">
              <p className="ofdm-hint">Shared BPSK frame · Seed {result.metadata.seed}</p>
              <button type="button" className="reset-button" onClick={() =>
                downloadFile('radiotwin-joint-ofdm.json', JSON.stringify(result, null, 2), 'application/json')}>
                <Download size={15} /> Export joint JSON
              </button>
            </div>
          </> : <div className="ofdm-empty"><Activity size={24} aria-hidden="true" />
            <p>{solve.pending ? 'Simulating both receivers…' : 'Run an OFDM frame through the communication and sensing receivers.'}</p>
          </div>}
          <p className="propagation-note">Synchronized AWGN communication and monostatic point-target sensing. Markers show detector candidates, which may include false alarms or sidelobes.</p>
        </div>
      </section>
    </div>
  );
}
