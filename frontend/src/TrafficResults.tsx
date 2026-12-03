import { Route } from 'lucide-react';
import { useEffect, useRef } from 'react';
import { trafficRoute, type TrafficSample, type useTraffic } from './traffic';

type Metric = 'incoherent_power_dbm' | 'first_arrival_ns';
const metrics = [
  { key: 'incoherent_power_dbm', title: 'Incoherent path power', unit: 'dBm', step: 10, color: '#58dbe9' },
  { key: 'first_arrival_ns', title: 'First arrival delay', unit: 'ns', step: 50, color: '#ffbb73' },
] as const satisfies { key: Metric; title: string; unit: string; step: number; color: string }[];

function ProfilePlot({ metric, samples, index }: {
  metric: (typeof metrics)[number]; samples: TrafficSample[]; index: number;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const element = canvas.current;
    const ctx = element?.getContext('2d');
    if (!element || !ctx) return;
    const plot = ctx;
    const values = samples.map((sample) => sample[metric.key]);
    const finite = values.filter((value) => value !== null);
    const maxTime = samples[samples.length - 1].time_s;

    function render(target: HTMLCanvasElement) {
      const width = target.clientWidth;
      const height = target.clientHeight;
      if (!width || !height) return;
      const factor = window.devicePixelRatio;
      target.width = Math.round(width * factor);
      target.height = Math.round(height * factor);
      plot.scale(factor, factor);
      plot.font = '11px system-ui';
      plot.fillStyle = '#9aabb9';
      if (!finite.length) {
        plot.fillText('No modeled path on this route.', 12, 24);
        return;
      }
      const left = 40;
      const right = width - 15;
      const top = 12;
      const bottom = height - 25;
      const min = Math.floor(Math.min(...finite) / metric.step) * metric.step;
      const max = Math.max(min + metric.step, Math.ceil(Math.max(...finite) / metric.step) * metric.step);
      const x = (time: number) => left + time / maxTime * (right - left);
      const y = (value: number) => top + (max - value) / (max - min) * (bottom - top);
      for (const value of [min, (min + max) / 2, max]) {
        plot.strokeStyle = '#2c3d4b';
        plot.beginPath();
        plot.moveTo(left, y(value));
        plot.lineTo(right, y(value));
        plot.stroke();
        plot.textAlign = 'right';
        plot.fillText(String(value), left - 7, y(value) + 4);
      }
      for (const time of [0, maxTime / 2, maxTime]) {
        plot.textAlign = time === 0 ? 'left' : time === maxTime ? 'right' : 'center';
        plot.fillText(`${time.toFixed(1)} s`, x(time), bottom + 17);
      }
      const cursorX = x(samples[index].time_s);
      plot.strokeStyle = '#8397a8';
      plot.setLineDash([3, 4]);
      plot.beginPath();
      plot.moveTo(cursorX, top);
      plot.lineTo(cursorX, bottom);
      plot.stroke();
      plot.setLineDash([]);
      plot.strokeStyle = metric.color;
      plot.lineWidth = 1.5;
      plot.beginPath();
      values.forEach((value, i) => {
        if (value === null) return;
        if (i === 0 || values[i - 1] === null) plot.moveTo(x(samples[i].time_s), y(value));
        else plot.lineTo(x(samples[i].time_s), y(value));
      });
      plot.stroke();
      values.forEach((value, i) => {
        if (value === null) return;
        plot.fillStyle = i === index ? '#e7eef4' : metric.color;
        plot.beginPath();
        plot.arc(x(samples[i].time_s), y(value), i === index ? 4.5 : 2.8, 0, Math.PI * 2);
        plot.fill();
      });
    }

    render(element);
    const observer = new ResizeObserver(() => render(element));
    observer.observe(element);
    return () => observer.disconnect();
  }, [index, metric, samples]);

  return (
    <div className="traffic-chart">
      <h3>{metric.title} ({metric.unit})</h3>
      <canvas ref={canvas} role="img" aria-label={`${metric.title} in ${metric.unit} versus route time in seconds. Values in the sample table.`} />
    </div>
  );
}

function stateOf(sample: TrafficSample) {
  return sample.has_los ? 'Direct' : sample.paths.length ? 'Reflected only' : 'No modeled path';
}

export function TrafficResults({ traffic, rtReady }: { traffic: ReturnType<typeof useTraffic>; rtReady: boolean }) {
  const { trace, pending, valid, stale, completed, error, sample, index, seek, playing, togglePlayback } = traffic;
  const result = completed?.result;
  const status = pending ? 'Tracing route…' : !valid ? 'Check inputs' : result ? 'Calculated'
    : error ? 'Trace failed' : stale ? 'Parameters changed' : 'Ready to trace';
  const turn = result?.samples.find((point, i, points) =>
    i > 0 && points[i - 1].has_los && !point.has_los && point.paths.length > 0);

  return (
    <section className="panel propagation" aria-labelledby="traffic-heading">
      <header className="panel-head">
        <h2 id="traffic-heading"><Route /> Traffic trajectory</h2>
        <span className="solver-status" data-ready={!!result} role="status" aria-label="Traffic status">{status}</span>
      </header>
      <div className="traffic-body" aria-busy={pending}>
        <div className="traffic-run">
          <div>
            <p className="model-note">Eastbound lane · {trafficRoute.sample_spacing_m} m spacing · {trafficRoute.speed_m_s} m/s · Isotropic TX/RX</p>
            <p className="propagation-note">Quasi-static Sionna RT snapshots with direct paths and one specular bounce.</p>
          </div>
          <button type="button" className="reset-button" disabled={!valid || !rtReady || pending} onClick={trace}>
            {pending ? 'Tracing…' : 'Trace route'}
          </button>
        </div>
        {!valid && <p className="propagation-note">Traffic tracing accepts 1–100 GHz and −120 to 100 dBm.</p>}
        {error && <p className="propagation-error" role="alert">{error}</p>}
        {result && sample && (
          <>
            <div className="traffic-playback">
              <button type="button" className="reset-button" onClick={togglePlayback}>{playing ? 'Pause route' : 'Play route'}</button>
              <label className="traffic-seek">
                <span>Sample {index + 1} / {result.samples.length}</span>
                <input type="range" min={0} max={result.samples.length - 1} value={index}
                  aria-label="Route sample" aria-valuetext={`${sample.time_s.toFixed(1)} seconds, ${sample.distance_m} meters along route`}
                  onChange={(event) => seek(Number(event.target.value))} />
              </label>
              <span data-testid="traffic-time">{sample.time_s.toFixed(1)} s · {sample.distance_m} m</span>
            </div>
            <dl className="traffic-readout">
              <div><dt>RX position (m)</dt><dd data-testid="traffic-position">{sample.position_m.map((v) => v.toFixed(1)).join(', ')}</dd></div>
              <div><dt>Link state</dt><dd data-testid="traffic-link-state">{stateOf(sample)}</dd></div>
              {metrics.map(({ key, title, unit }) => (
                <div key={key}><dt>{title} ({unit})</dt><dd data-testid={`traffic-${key}`}>{sample[key]?.toFixed(2) ?? '—'}</dd></div>
              ))}
            </dl>
            <div className="traffic-charts">
              {metrics.map((metric) => <ProfilePlot key={metric.key} metric={metric} samples={result.samples} index={index} />)}
            </div>
            {turn && <p className="propagation-note" data-testid="traffic-transition">At {turn.time_s.toFixed(1)} s
              (X = {turn.position_m[0].toFixed(0)} m), the direct path disappears and the first detected path is reflected.</p>}
            <p className="propagation-note">Gaps indicate no modeled value. Points are discrete samples. {result.engine} · Seed {result.seed}</p>
            <details className="traffic-samples">
              <summary>View all {result.samples.length} samples</summary>
              <div className="ray-table-scroll" tabIndex={0} aria-label="Scrollable route sample table">
                <table className="ray-table" aria-label="Route sample data">
                  <thead><tr><th scope="col">Time (s)</th><th scope="col">Distance (m)</th><th scope="col">RX coordinates (m)</th>
                    <th scope="col">Link state</th><th scope="col">Power (dBm)</th><th scope="col">First arrival (ns)</th></tr></thead>
                  <tbody>
                    {result.samples.map((point) => (
                      <tr key={point.distance_m}>
                        <th scope="row">{point.time_s.toFixed(1)}</th><td>{point.distance_m}</td>
                        <td>{point.position_m.map((v) => v.toFixed(1)).join(', ')}</td><td>{stateOf(point)}</td>
                        <td>{point.incoherent_power_dbm?.toFixed(2) ?? '—'}</td><td>{point.first_arrival_ns?.toFixed(2) ?? '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          </>
        )}
      </div>
    </section>
  );
}
