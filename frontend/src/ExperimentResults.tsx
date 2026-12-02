import { useEffect, useRef } from 'react';
import { displayValue, metrics, scanTitle, scanUnit, type ExperimentResult } from './experiment';

export const displayNumber = (value: number | null) => value === null ? '—' : Number(value.toPrecision(8)).toString();

function ComparisonPlot({ result, metric }: { result: ExperimentResult; metric: (typeof metrics)[number] }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const axis = result.configuration.scan.axis;

  useEffect(() => {
    const element = canvas.current;
    const ctx = element?.getContext('2d');
    if (!element || !ctx) return;
    const values = result.points.map(metric.value);
    const present = values.filter((value) => value !== null);
    const plot = ctx;

    function render() {
      const target = element!;
      const { clientWidth: width, clientHeight: height } = target;
      if (!width || !height) return;
      const factor = window.devicePixelRatio;
      target.width = Math.round(width * factor);
      target.height = Math.round(height * factor);
      plot.scale(factor, factor);
      plot.font = '11px system-ui';
      plot.fillStyle = '#9aabb9';
      if (!present.length) {
        plot.fillText('No modeled values in this scan.', 12, 24);
        return;
      }
      const min = Math.floor(Math.min(...present) / metric.step) * metric.step;
      const max = Math.max(min + metric.step, Math.ceil(Math.max(...present) / metric.step) * metric.step);
      const bottom = height - 35;
      const left = 47;
      const right = width - 15;
      const x = (index: number) => left + index / (values.length - 1) * (right - left);
      const y = (value: number) => 12 + (max - value) / (max - min) * (bottom - 12);
      for (const tick of [min, (min + max) / 2, max]) {
        plot.strokeStyle = '#2c3d4b';
        plot.beginPath();
        plot.moveTo(left, y(tick));
        plot.lineTo(right, y(tick));
        plot.stroke();
        plot.textAlign = 'right';
        plot.fillText(String(tick), left - 7, y(tick) + 4);
      }
      const last = values.length - 1;
      for (const index of new Set([0, Math.floor(last / 2), last])) {
        plot.textAlign = index === 0 ? 'left' : index === last ? 'right' : 'center';
        plot.fillText(displayNumber(displayValue(result.points[index].value, axis)), x(index), bottom + 15);
      }
      plot.textAlign = 'center';
      plot.fillText(`${scanTitle[axis]} (${scanUnit[axis]})`, (left + right) / 2, height - 5);
      plot.strokeStyle = metric.color;
      plot.lineWidth = 1.5;
      plot.fillStyle = metric.color;
      values.forEach((value, index) => {
        if (value === null) return;
        const previous = values[index - 1];
        if (previous !== undefined && previous !== null) {
          plot.beginPath();
          plot.moveTo(x(index - 1), y(previous));
          plot.lineTo(x(index), y(value));
          plot.stroke();
        }
        plot.beginPath();
        plot.arc(x(index), y(value), 3, 0, Math.PI * 2);
        plot.fill();
      });
    }

    render();
    const observer = new ResizeObserver(render);
    observer.observe(element);
    return () => observer.disconnect();
  }, [axis, metric, result]);

  return <div className="traffic-chart">
    <h3>{metric.title} ({metric.unit})</h3>
    <canvas ref={canvas} role="img" aria-label={`${metric.title} in ${metric.unit} versus ${scanTitle[axis]} in ${scanUnit[axis]}. Values in the experiment table.`} />
  </div>;
}

export function ExperimentResults({ result }: { result: ExperimentResult }) {
  const { base, scan: { axis } } = result.configuration;
  const { engine, variant, seed, path_samples } = result.points[0];
  const coords = ({ x, y, z }: typeof base.tx) => [x, y, z].map(displayNumber).join(', ');

  return <>
    <p className="propagation-note">
      Run {result.id} · {result.started_at} · {displayNumber(result.elapsed_ms / 1000)} s · {engine} · {variant} · Seed {seed} · {path_samples.toLocaleString('en-US')} path samples per point
    </p>
    <p className="propagation-note">
      Base TX ({coords(base.tx)}) m · RX ({coords(base.rx)}) m · {displayNumber(base.frequency_hz / 1e9)} GHz · {base.tx_power_dbm} dBm · {base.tx_pattern === 'iso' ? 'Isotropic TX' : 'Vertical dipole TX'}
    </p>
    <div className="traffic-charts">
      {metrics.map((metric) => <ComparisonPlot key={metric.unit} result={result} metric={metric} />)}
    </div>
    <div className="ray-table-scroll" tabIndex={0} aria-label="Scrollable experiment data">
      <table className="ray-table" aria-label="Experiment data">
        <thead><tr><th scope="col">{scanTitle[axis]} ({scanUnit[axis]})</th><th scope="col">Paths</th>
          {metrics.map(({ title, unit }) => <th key={unit} scope="col">{title} ({unit})</th>)}</tr></thead>
        <tbody>{result.points.map((point) => <tr key={point.value}>
          <th scope="row">{displayNumber(displayValue(point.value, axis))}</th><td>{point.paths.length}</td>
          {metrics.map((metric) => <td key={metric.unit}>{displayNumber(metric.value(point))}</td>)}
        </tr>)}</tbody>
      </table>
    </div>
    <p className="propagation-note">Gaps indicate no modeled value. The solver includes direct paths and one specular bounce.</p>
  </>;
}
