import { Activity } from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { type Positions } from './sceneModel';

type Link = {
  distance_m: number;
  fspl_db: number;
  delay_ns: number;
  received_power_dbm: number;
};

export type Coverage = {
  height_m: number;
  half_extent_m: number;
  cell_size_m: number;
  received_power_dbm: (number | null)[][];
};

type Result = { minimum_distance_m: number; link: Link; coverage: Coverage };
type Inputs = Positions & { frequency_hz: number; tx_power_dbm: number };
type Outcome = {
  request: { inputs: Inputs; retry: number };
} & ({ result: Result } | { error: string; retryable: boolean });

const metrics = [
  ['Link distance', 'distance_m', 'm'],
  ['Path loss (FSPL)', 'fspl_db', 'dB'],
  ['One-way delay', 'delay_ns', 'ns'],
  ['Received power', 'received_power_dbm', 'dBm'],
] as const;

const scaleMin = -90;
const scaleMax = -30;
const colors = [[23, 23, 67], [49, 69, 132], [42, 130, 149], [113, 196, 164], [248, 226, 139]];
const gradient = `linear-gradient(to right, ${colors.map((color) => `rgb(${color.join(',')})`).join(',')})`;

export function CoverageMap({ coverage, positions }: { coverage: Coverage; positions: Positions }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const { height_m: height, cell_size_m: spacing, half_extent_m: half, received_power_dbm: rows } = coverage;
  const width = rows[0].length;

  useEffect(() => {
    const context = canvas.current?.getContext('2d');
    if (!context) return;
    const image = context.createImageData(width, rows.length);
    rows.forEach((row, y) => row.forEach((power, x) => {
      if (power === null) return;
      const fraction = Math.max(0, Math.min(1, (power - scaleMin) / (scaleMax - scaleMin)));
      const colorIndex = fraction * (colors.length - 1);
      const low = Math.min(Math.floor(colorIndex), colors.length - 2);
      const blend = colorIndex - low;
      const pixel = (y * width + x) * 4;
      for (let channel = 0; channel < 3; channel += 1) {
        image.data[pixel + channel] = colors[low][channel] * (1 - blend) + colors[low + 1][channel] * blend;
      }
      image.data[pixel + 3] = 255;
    }));
    context.putImageData(image, 0, 0);
  }, [rows, width]);

  return (
    <div className="coverage">
      <div className="coverage-heading">
        <h3>Coverage at Z = {height} m</h3>
        <span>↑ North · East →</span>
      </div>
      <div className="coverage-map">
        <canvas ref={canvas} width={width} height={rows.length} role="img"
          aria-label={`Received power heatmap at ${height} m, ${width} by ${rows.length} cells, ${spacing} m spacing. North is up.`} />
        {(['tx', 'rx'] as const).map((id) => (
          <span key={id} className={`coverage-marker ${id}`} aria-hidden="true"
            style={{
              left: `${(positions[id].x + half) / (2 * half) * 100}%`,
              top: `${(half - positions[id].y) / (2 * half) * 100}%`,
            }}>{id === 'tx' ? 'T' : 'R'}</span>
        ))}
      </div>
      <div className="coverage-scale" aria-label="Received power color scale in dBm">
        <div className="coverage-gradient" style={{ background: gradient }} />
        <div><span>≤ −90</span><span>−60 dBm</span><span>≥ −30</span></div>
      </div>
      <p className="coverage-key">{width} × {rows.length} cells · {spacing} m spacing · T: TX · R: RX</p>
    </div>
  );
}

export function PropagationResults({ positions, frequencyHz, txPowerDbm }: {
  positions: Positions;
  frequencyHz: number | null;
  txPowerDbm: number | null;
}) {
  const [retry, setRetry] = useState(0);
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const request = useMemo(() => {
    if (frequencyHz === null || txPowerDbm === null) return null;
    return { inputs: { ...positions, frequency_hz: frequencyHz, tx_power_dbm: txPowerDbm }, retry };
  }, [positions, frequencyHz, txPowerDbm, retry]);

  useEffect(() => {
    if (!request) return;
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      try {
        const response = await fetch('/api/propagation', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(request.inputs),
          signal: AbortSignal.any([controller.signal, AbortSignal.timeout(8000)]),
        });
        if (response.status === 422) {
          const { detail } = await response.json();
          if (!controller.signal.aborted) setOutcome({ request, error: detail, retryable: false });
          return;
        }
        if (!response.ok) throw new Error('Propagation request failed');
        const result: Result = await response.json();
        if (!controller.signal.aborted) setOutcome({ request, result });
      } catch {
        if (!controller.signal.aborted) {
          setOutcome({ request, error: 'Start the local propagation API and try again.', retryable: true });
        }
      }
    }, 200);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [request]);

  const current = outcome?.request === request ? outcome : null;
  const result = current && 'result' in current ? current.result : null;
  const failure = current && 'error' in current ? current : null;
  const pending = request !== null && current === null;
  const status = result ? 'Calculated' : failure?.retryable ? 'API unavailable'
    : !request || failure ? 'Check inputs' : 'Calculating…';

  return (
    <section className="panel propagation" aria-labelledby="propagation-heading">
      <header className="panel-head">
        <h2 id="propagation-heading"><Activity /> Propagation results</h2>
        <span className="solver-status" data-ready={result !== null} role="status"
          aria-label="Propagation status">{status}</span>
      </header>
      <div className="propagation-body" aria-busy={pending}>
        <div>
          <p className="model-note">Free-space analytical model · Building blockage and reflections omitted</p>
          {result && (
            <>
              <dl className="propagation-metrics">
                {metrics.map(([label, key, unit]) => (
                  <div key={key}>
                    <dt>{label}</dt>
                    <dd data-testid={key}>{result.link[key].toFixed(2)} <span>{unit}</span></dd>
                  </div>
                ))}
              </dl>
              <p className="propagation-note">0 dBi at each antenna · Far-field assumption · Blank cells are closer than {result.minimum_distance_m} m to TX.</p>
            </>
          )}
          {!request && <p className="propagation-note">Enter a valid frequency and transmit power.</p>}
          {failure && (
            <div className="propagation-error">
              <p role="alert">{failure.error}</p>
              {failure.retryable && <button type="button" onClick={() => setRetry(retry + 1)}>Retry calculation</button>}
            </div>
          )}
        </div>
        {result && <CoverageMap coverage={result.coverage} positions={positions} />}
      </div>
    </section>
  );
}
