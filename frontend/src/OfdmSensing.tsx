import { Activity, Crosshair, Download } from 'lucide-react';
import { useEffect, useId, useMemo, useRef, useState } from 'react';
import { downloadFile } from './experiment';
import { defaultProcessing, OfdmProcessing, type Processing } from './OfdmProcessing';
import { useManualSolver } from './useManualSolver';

type Inputs = Processing & { range_m: number; velocity_m_s: number; subcarriers: number; symbols: number; snr_db: number | null };
export type Spectrum = {
  range_m: number[];
  velocity_m_s: number[];
  relative_power_db: number[][];
};
export type Peak = {
  range_index: number; velocity_index: number; range_m: number; velocity_m_s: number;
  interpolated?: { range_m: number; velocity_m_s: number };
};
type Result = Spectrum & {
  configuration: Inputs;
  waveform: { occupied_bandwidth_hz: number; observation_s: number };
  range_bin_m: number;
  velocity_bin_m_s: number;
  peak: Peak & { range_error_m: number; velocity_error_m_s: number };
  detections?: Peak[];
};

const palette = ['#151c35', '#254675', '#268092', '#6fc5a0', '#f8e28b'];
const number = (value: number) => value.toFixed(2);
const clampIndex = (index: number, length: number) => Math.max(0, Math.min(length - 1, index));

function colorGradient(context: CanvasRenderingContext2D, start: number, end: number) {
  const gradient = context.createLinearGradient(start, 0, end, 0);
  palette.forEach((color, index) => gradient.addColorStop(index / (palette.length - 1), color));
  return gradient;
}

export function RangeDoppler({ result, peaks, description, referenceLabel = 'Peak' }: {
  result: Spectrum; peaks: Peak[]; description: string; referenceLabel?: string;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const titleId = useId();
  const [scaleFloor, setScaleFloor] = useState(-45);
  const [cursor, setCursor] = useState<{ column: number; row: number } | null>(null);
  const { range_m: ranges, velocity_m_s: velocities, relative_power_db: rows } = result;
  const width = ranges.length;
  const height = velocities.length;
  const column = cursor ? clampIndex(cursor.column, width) : null;
  const row = cursor ? clampIndex(cursor.row, height) : null;

  useEffect(() => {
    const context = canvas.current?.getContext('2d');
    if (!context) return;
    const strip = document.createElement('canvas');
    strip.width = 256;
    strip.height = 1;
    const stripContext = strip.getContext('2d')!;
    stripContext.fillStyle = colorGradient(stripContext, 0, 256);
    stripContext.fillRect(0, 0, 256, 1);
    const colorData = stripContext.getImageData(0, 0, 256, 1).data;
    const image = context.createImageData(width, height);
    rows.forEach((row, y) => row.forEach((value, x) => {
      const fraction = Math.max(0, (value - scaleFloor) / -scaleFloor);
      const offset = 4 * Math.min(255, Math.round(fraction * 255));
      image.data.set(colorData.subarray(offset, offset + 4), 4 * ((height - 1 - y) * width + x));
    }));
    context.putImageData(image, 0, 0);
  }, [rows, width, height, scaleFloor]);

  function exportPng() {
    if (!canvas.current) return;
    const chart = document.createElement('canvas');
    chart.width = 1024;
    chart.height = 630;
    const ctx = chart.getContext('2d');
    if (!ctx) return;
    const left = 104, top = 62, plotWidth = 880, plotHeight = 432;
    ctx.fillStyle = '#101923';
    ctx.fillRect(0, 0, chart.width, chart.height);
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(canvas.current, left, top, plotWidth, plotHeight);
    ctx.fillStyle = '#e7eef4';
    ctx.font = 'bold 22px sans-serif';
    ctx.fillText('Range–Doppler spectrum', left, 36);
    ctx.font = '14px monospace';
    ctx.textAlign = 'center';
    for (const x of [0, Math.floor(width / 2), width - 1]) {
      ctx.fillText(number(ranges[x]), left + (x + 0.5) * plotWidth / width, 518);
    }
    ctx.fillText('Range (m)', left + plotWidth / 2, 542);
    ctx.textAlign = 'right';
    for (const y of [0, Math.floor(height / 2), height - 1]) {
      ctx.fillText(number(velocities[y]), left - 9, top + (height - y - 0.5) * plotHeight / height + 5);
    }
    ctx.save();
    ctx.translate(25, top + plotHeight / 2);
    ctx.rotate(-Math.PI / 2);
    ctx.textAlign = 'center';
    ctx.fillText('Radial velocity (m/s)', 0, 0);
    ctx.restore();
    ctx.strokeStyle = '#fff';
    for (const peak of peaks) {
      const x = left + (peak.range_index + 0.5) * plotWidth / width;
      const y = top + (height - peak.velocity_index - 0.5) * plotHeight / height;
      ctx.beginPath();
      ctx.moveTo(x - 6, y); ctx.lineTo(x + 6, y);
      ctx.moveTo(x, y - 6); ctx.lineTo(x, y + 6);
      ctx.stroke();
    }
    ctx.fillStyle = colorGradient(ctx, left, left + plotWidth);
    ctx.fillRect(left, 559, plotWidth, 14);
    ctx.fillStyle = '#e7eef4';
    ctx.textAlign = 'left';
    ctx.fillText(`≤ ${scaleFloor} dB`, left, 595);
    ctx.textAlign = 'right';
    ctx.fillText(`0 dB · ${referenceLabel}`, left + plotWidth, 595);
    ctx.textAlign = 'center';
    ctx.fillText('Relative power', left + plotWidth / 2, 595);
    chart.toBlob((png) => { if (png) downloadFile('radiotwin-range-doppler.png', png, 'image/png'); });
  }

  return (
    <figure className="ofdm-figure" aria-labelledby={titleId}>
      <figcaption id={titleId}>Range–Doppler spectrum</figcaption>
      <div className="spectrum-controls">
        <label>Color floor <select value={scaleFloor} onChange={(event) => setScaleFloor(Number(event.target.value))}>
          {[-60, -45, -30].map((floor) => <option key={floor} value={floor}>{floor} dB</option>)}
        </select></label>
        <button className="reset-button" type="button" onClick={exportPng}><Download size={15} /> Export spectrum PNG</button>
      </div>
      <div className="ofdm-plot">
        <span className="ofdm-y-title">Radial velocity (m/s)</span>
        <div className="ofdm-y-ticks" aria-hidden="true">
          {[height - 1, (height - 1) / 2, 0].map((row) =>
            <span key={row} style={{ bottom: `${(row + 0.5) * 100 / height}%` }}>
              {row === (height - 1) / 2 ? '0' : number(velocities[row])}
            </span>)}
        </div>
        <div className="ofdm-map">
          <canvas ref={canvas} width={width} height={height} role="img" tabIndex={0}
            aria-label={`Range–Doppler heatmap. ${description} Positive velocities point up. Use arrow keys to inspect cells.`}
            onPointerMove={(event) => {
              const bounds = event.currentTarget.getBoundingClientRect();
              setCursor({ column: clampIndex(Math.floor((event.clientX - bounds.left) * width / bounds.width), width),
                row: clampIndex(height - 1 - Math.floor((event.clientY - bounds.top) * height / bounds.height), height) });
            }}
            onPointerLeave={() => setCursor(null)} onBlur={() => setCursor(null)}
            onKeyDown={(event) => {
              const deltas: Record<string, [number, number]> = { ArrowLeft: [-1, 0], ArrowRight: [1, 0],
                ArrowDown: [0, -1], ArrowUp: [0, 1] };
              const delta = deltas[event.key];
              if (!delta) return;
              event.preventDefault();
              setCursor({ column: clampIndex((column ?? 0) + delta[0], width),
                row: clampIndex((row ?? Math.floor(height / 2)) + delta[1], height) });
            }} />
          {peaks.map((peak) => <span key={`${peak.range_index}-${peak.velocity_index}`} className="ofdm-peak" aria-hidden="true" style={{
            left: `${(peak.range_index + 0.5) * 100 / width}%`,
            bottom: `${(peak.velocity_index + 0.5) * 100 / height}%`,
          }}><Crosshair size={20} /></span>)}
          {column !== null && row !== null && <span className="spectrum-cursor" aria-hidden="true"
            style={{ left: `${(column + 0.5) * 100 / width}%`, bottom: `${(row + 0.5) * 100 / height}%` }} />}
        </div>
        <div className="ofdm-x-ticks" aria-hidden="true">
          {[0, Math.floor(width / 2), width - 1].map((column) =>
            <span key={column} style={{ left: `${(column + 0.5) * 100 / width}%` }}>
              {column === 0 ? '0' : number(ranges[column])}
            </span>)}
        </div>
        <span className="ofdm-x-title">Range (m)</span>
      </div>
      <output className="spectrum-readout" aria-label="Spectrum cell">
        {column === null || row === null ? 'Hover or use arrow keys to inspect a cell.' :
          `${ranges[column]} m · ${velocities[row]} m/s · ${rows[row][column]} dB`}
      </output>
      <div className="coverage-scale" aria-label={`Color scale, power relative to ${referenceLabel.toLowerCase()}`}>
        <div className="coverage-gradient" style={{ background: `linear-gradient(to right, ${palette.join(', ')})` }} />
        <div><span>≤ {scaleFloor} dB</span><span>Relative power</span><span>0 dB · {referenceLabel}</span></div>
      </div>
    </figure>
  );
}

export function OfdmSensing() {
  const [range, setRange] = useState('80');
  const [speed, setSpeed] = useState('-12');
  const [subcarriers, setSubcarriers] = useState(128);
  const [symbols, setSymbols] = useState(256);
  const [snr, setSnr] = useState('');
  const [processing, setProcessing] = useState(defaultProcessing);
  const inputs = useMemo<Inputs>(() => ({
    range_m: Number(range), velocity_m_s: Number(speed), subcarriers, symbols, snr_db: snr === '' ? null : Number(snr), ...processing,
  }), [range, speed, subcarriers, symbols, snr, processing]);
  const solve = useManualSolver<Inputs, Result>('/api/isac/ofdm', inputs, 'Could not run the OFDM simulation. Check that the local API is running and retry.');
  const result = solve.completed?.result;

  return (
    <div className="ofdm-workbench">
      <section className="panel" aria-labelledby="ofdm-input-title">
        <header className="panel-head"><h2 id="ofdm-input-title"><Crosshair /> Simulation setup</h2></header>
        <form className="ofdm-form" onSubmit={(event) => { event.preventDefault(); void solve.trace(); }}>
          <fieldset disabled={solve.pending}>
            <label>Target range (m)<input type="number" min={1} max={250} step="any" required
              value={range} onChange={(event) => setRange(event.target.value)} /></label>
            <label>Radial velocity (m/s)<input type="number" min={-30} max={30} step="any" required
              aria-describedby="ofdm-velocity-convention"
              value={speed} onChange={(event) => setSpeed(event.target.value)} /></label>
            <p id="ofdm-velocity-convention" className="ofdm-hint">Positive velocity means approaching.</p>
            <label>Subcarriers<select value={subcarriers} onChange={(event) => setSubcarriers(Number(event.target.value))}>
              {[64, 128, 256].map((size) => <option key={size}>{size}</option>)}
            </select></label>
            <label>OFDM symbols<select value={symbols} onChange={(event) => setSymbols(Number(event.target.value))}>
              {[64, 128, 256].map((size) => <option key={size}>{size}</option>)}
            </select></label>
            <label>Echo SNR<select value={snr} onChange={(event) => setSnr(event.target.value)}>
              <option value="">Noiseless</option>
              {[-20, -10, 0, 10, 20, 40].map((value) => <option key={value} value={value}>{value} dB</option>)}
            </select></label>
            <OfdmProcessing settings={processing} update={setProcessing} optionalCfar />
            <button className="apply-button" type="submit">{solve.pending ? 'Running…' : 'Run OFDM simulation'}</button>
          </fieldset>
          <p className="ofdm-hint">24 GHz carrier · 120 kHz subcarrier spacing</p>
        </form>
      </section>
      <section className="panel" aria-labelledby="ofdm-output-title">
        <header className="panel-head">
          <h2 id="ofdm-output-title"><Activity /> Sensing results</h2>
          <span role="status" className="solver-status" data-ready={Boolean(result)}>
            {solve.pending ? 'Computing' : result ? 'Simulated' : solve.stale ? 'Inputs changed' : solve.error ? 'Failed' : 'Ready'}
          </span>
        </header>
        <div className="ofdm-output">
          {solve.error && <p className="form-error" role="alert">{solve.error}</p>}
          {result ? <>
            <RangeDoppler result={result} peaks={result.detections ?? [result.peak]}
              description={`Peak at ${number(result.peak.range_m)} m and ${number(result.peak.velocity_m_s)} m/s.`} />
            <div className="ofdm-summary">
              <div className="ray-table-scroll">
                <table className="ray-table" aria-label="OFDM target and estimate">
                  <thead><tr><th scope="col">Metric</th><th scope="col">Truth</th><th scope="col">Estimate</th><th scope="col">Error</th><th scope="col">FFT bin</th></tr></thead>
                  <tbody>
                    <tr><th scope="row">Range (m)</th><td>{number(result.configuration.range_m)}</td>
                      <td>{number(result.peak.range_m)}</td><td>{number(result.peak.range_error_m)}</td><td>{number(result.range_bin_m)}</td></tr>
                    <tr><th scope="row">Velocity (m/s)</th><td>{number(result.configuration.velocity_m_s)}</td>
                      <td>{number(result.peak.velocity_m_s)}</td><td>{number(result.peak.velocity_error_m_s)}</td><td>{number(result.velocity_bin_m_s)}</td></tr>
                  </tbody>
                </table>
              </div>
              {result.peak.interpolated && <p className="ofdm-hint">
                Sub-bin estimate {number(result.peak.interpolated.range_m)} m · {number(result.peak.interpolated.velocity_m_s)} m/s.
                The physical resolution is unchanged.
              </p>}
              <div className="ofdm-export">
                <p className="ofdm-hint">{number(result.waveform.occupied_bandwidth_hz / 1e6)} MHz occupied bandwidth · {number(result.waveform.observation_s * 1e3)} ms observation</p>
                <button type="button" className="reset-button" onClick={() =>
                  downloadFile('radiotwin-ofdm.json', JSON.stringify(result, null, 2), 'application/json')}>
                  <Download size={15} /> Export OFDM JSON
                </button>
              </div>
            </div>
          </> : <div className="ofdm-empty"><Activity size={24} aria-hidden="true" />
            <p>{solve.pending ? 'Calculating the range–Doppler spectrum…' : 'Run the simulation to calculate a range–Doppler spectrum.'}</p>
          </div>}
          <p className="propagation-note">Analytic baseband model with one point target, perfect synchronization and optional additive noise. Buildings, clutter and self-interference are omitted.</p>
        </div>
      </section>
    </div>
  );
}
