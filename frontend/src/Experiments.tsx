import { FlaskConical } from 'lucide-react';
import { useRef, useState, type ChangeEvent, type FormEvent } from 'react';
import { displayValue, downloadFile, makeConfig, resultCsv, scanInputs, scanTitle, scanUnit, scanValues,
  validConfig, type ExperimentConfig, type ExperimentResult, type LinkPoint, type ScanAxis } from './experiment';
import { ExperimentResults } from './ExperimentResults';
import type { RayTracingRequest } from './rayTracing';

const initialRange = { frequency_hz: ['3', '6'], tx_height_m: ['12', '24'] };

export function Experiments({ base, loadBase, rtReady }: {
  base: RayTracingRequest;
  loadBase: (base: RayTracingRequest) => void;
  rtReady: boolean;
}) {
  const [axis, setAxis] = useState<ScanAxis>('frequency_hz');
  const [[start, end], setRange] = useState(initialRange.frequency_hz);
  const [count, setCount] = useState('4');
  const [progress, setProgress] = useState<number | null>(null);
  const [completed, setCompleted] = useState<ExperimentResult | null>(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const scanController = useRef<AbortController | null>(null);
  const factor = axis === 'frequency_hz' ? 1e9 : 1;
  const unit = scanUnit[axis];
  const config = makeConfig(base, { axis, start: Number(start) * factor, end: Number(end) * factor, points: Number(count) });
  const valid = validConfig(config);
  const pending = progress !== null;
  const result = completed && JSON.stringify(completed.configuration) === JSON.stringify(config) ? completed : null;
  const status = pending ? `Calculated ${progress} / ${count}` : result ? 'Calculated'
    : error ? 'Check experiment' : completed ? 'Parameters changed' : 'Ready to run';

  async function run(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!valid || !rtReady || scanController.current) return;
    const controller = new AbortController();
    scanController.current = controller;
    const points: ExperimentResult['points'] = [];
    const started_at = new Date().toISOString();
    const startTime = performance.now();
    const id = crypto.randomUUID();
    setProgress(0);
    setCompleted(null);
    setError('');
    setNotice('');
    try {
      for (const value of scanValues(config.scan)) {
        controller.signal.throwIfAborted();
        const response = await fetch('/api/experiments/link', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(scanInputs(config, value)),
          signal: AbortSignal.any([controller.signal, AbortSignal.timeout(60000)]),
        });
        if (!response.ok) {
          const detail = await response.json().catch(() => null);
          throw new Error(typeof detail?.detail === 'string' ? detail.detail : 'The local API could not calculate this point.');
        }
        const point: LinkPoint = await response.json();
        controller.signal.throwIfAborted();
        points.push({ ...point, value });
        setProgress(points.length);
      }
      setCompleted({ schema_version: 1, kind: 'experiment_result', mode: 'ray_traced', id, started_at,
        elapsed_ms: Math.round(performance.now() - startTime), configuration: config, points });
    } catch (failure) {
      if (controller.signal.aborted) {
        setNotice(`Scan canceled after ${points.length} / ${config.scan.points} points.`);
      } else {
        const reason = failure instanceof Error ? failure.message : 'Check the local API and retry.';
        setError(`Point ${points.length + 1} of ${config.scan.points} failed. ${reason}`);
      }
    } finally {
      scanController.current = null;
      setProgress(null);
    }
  }

  async function importConfig(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file || pending) return;
    setError('');
    setNotice('');
    try {
      if (file.size > 32_768) throw new Error();
      const candidate: unknown = JSON.parse(await file.text());
      if (!validConfig(candidate)) throw new Error();
      const { axis: loadedAxis, start: first, end: last, points } = candidate.scan;
      const { tx, rx, frequency_hz, tx_power_dbm, tx_pattern } = candidate.base;
      loadBase({ tx: { x: tx.x, y: tx.y, z: tx.z }, rx: { x: rx.x, y: rx.y, z: rx.z },
        frequency_hz, tx_power_dbm, tx_pattern });
      setAxis(loadedAxis);
      setRange([String(displayValue(first, loadedAxis)), String(displayValue(last, loadedAxis))]);
      setCount(String(points));
      setNotice('Configuration loaded. Run the scan to calculate it.');
      setCompleted(null);
    } catch {
      setError('Choose a valid RadioTwin experiment configuration JSON (version 1).');
    }
  }

  function saveConfig(configuration: ExperimentConfig) {
    downloadFile('radiotwin-experiment-config.json', JSON.stringify(configuration, null, 2), 'application/json');
  }

  return <section className="panel propagation" aria-labelledby="experiment-heading">
    <header className="panel-head">
      <h2 id="experiment-heading"><FlaskConical /> Link experiment</h2>
      <span className="solver-status" data-ready={!!result} role="status" aria-label="Experiment status">{status}</span>
    </header>
    <div className="traffic-body" aria-busy={pending}>
      <p className="model-note">Sweep one parameter of the current stationary link with Sionna RT.</p>
      <form className="ray-actions experiment-controls" aria-label="Experiment configuration" onSubmit={run}>
        <label>Scan parameter<select value={axis} disabled={pending} onChange={(event) => {
          const next = event.target.value as ScanAxis;
          setAxis(next);
          setRange(initialRange[next]);
          setError('');
          setNotice('');
        }}>
          {Object.entries(scanTitle).map(([value, title]) => <option key={value} value={value}>{title}</option>)}
        </select></label>
        <label>Start ({unit})<input type="number" value={start} step="any" disabled={pending}
          onChange={(event) => setRange([event.target.value, end])} /></label>
        <label>End ({unit})<input type="number" value={end} step="any" disabled={pending}
          onChange={(event) => setRange([start, event.target.value])} /></label>
        <label>Points<input type="number" min={2} max={12} step={1} value={count} disabled={pending}
          onChange={(event) => setCount(event.target.value)} /></label>
        <button className="reset-button" type="submit" disabled={!valid || !rtReady || pending}>Run scan</button>
        {pending && <button className="reset-button" type="button" onClick={() => scanController.current?.abort()}>Cancel scan</button>}
        <button className="reset-button" type="button" disabled={!valid || pending} onClick={() => saveConfig(config)}>Save configuration</button>
        <label>Load configuration<input type="file" accept=".json,application/json" onChange={importConfig} disabled={pending} /></label>
      </form>
      {!valid && <p className="propagation-note">Use 2–12 points, start below end, 1–100 GHz or 0 &lt; height ≤ 60 m, and valid base settings.</p>}
      {!rtReady && <p className="propagation-note">Running a scan requires an RT-capable backend.</p>}
      {notice && <p className="form-success" role="status">{notice}</p>}
      {error && <p className="propagation-error" role="alert">{error}</p>}
      {result && <>
        <ExperimentResults result={result} />
        <div className="ray-actions">
          <button className="reset-button" type="button" onClick={() => downloadFile(`${result.id}.json`, JSON.stringify(result, null, 2), 'application/json')}>Export result JSON</button>
          <button className="reset-button" type="button" onClick={() => downloadFile(`${result.id}.csv`, resultCsv(result), 'text/csv')}>Export result CSV</button>
        </div>
      </>}
    </div>
  </section>;
}
