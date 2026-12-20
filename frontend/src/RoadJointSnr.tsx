import type { RoadJointRecord } from './RoadJointReview';

const series = [
  { key: 'baseline', label: 'Baseline A' },
  { key: 'comparison', label: 'Comparison B' },
] as const;

export function RoadJointSnr({ result, index }: { result: RoadJointRecord; index: number }) {
  const { samples } = result;
  const threshold = result.communication.coverage_threshold_db;
  const start = samples[0].time_s;
  const end = samples[samples.length - 1].time_s;
  let low = threshold, high = threshold;
  for (const sample of samples) {
    for (const { key } of series) {
      const snr = sample[key].snr_db;
      if (snr === null) continue;
      low = Math.min(low, snr);
      high = Math.max(high, snr);
    }
  }
  const padding = Math.max(1, (high - low) * 0.07);
  low -= padding;
  high += padding;
  const left = 58, right = 474, top = 35, bottom = 246;
  const x = (time: number) => left + (time - start) / (end - start) * (right - left);
  const y = (value: number) => bottom - (value - low) / (high - low) * (bottom - top);
  const cursor = x(samples[index].time_s);
  const ticks = [0, 0.25, 0.5, 0.75, 1];
  const tick = (value: number) => Number(value.toFixed(2)).toString();

  return <section className="road-review-plot">
    <h3>SNR along the route</h3>
    <svg viewBox="0 0 500 300" role="img" aria-label="Road SNR comparison">
      <g className="road-snr-axis">
        <text x="12" y="21">SNR (dB)</text>
        {ticks.map((fraction) => {
          const value = low + fraction * (high - low);
          return <g key={fraction}>
            <line x1={left} x2={right} y1={y(value)} y2={y(value)} />
            <text x={left - 7} y={y(value) + 4} textAnchor="end">{tick(value)}</text>
          </g>;
        })}
        {ticks.map((fraction) => {
          const time = start + fraction * (end - start);
          return <text key={fraction} x={x(time)} y={bottom + 20} textAnchor="middle">{tick(time)}</text>;
        })}
        <path d={`M${left} ${top}V${bottom}H${right}`} />
        <text x={(left + right) / 2} y="288" textAnchor="middle">Time (s)</text>
      </g>
      <line className="road-snr-threshold" x1={left} x2={right} y1={y(threshold)} y2={y(threshold)} />
      <line className="road-snr-cursor" aria-label="Selected sample cursor" x1={cursor} x2={cursor} y1={top} y2={bottom} />
      {series.map(({ key, label }) => {
        const commands: string[] = [];
        let connected = false;
        for (const sample of samples) {
          const snr = sample[key].snr_db;
          if (snr !== null) commands.push(`${connected ? 'L' : 'M'}${x(sample.time_s)} ${y(snr)}`);
          connected = snr !== null;
        }
        return <g key={key} className={`road-snr-${key}`}>
          <path aria-label={label} d={commands.join(' ')} />
          {samples.map((sample, i) => {
            const snr = sample[key].snr_db;
            return snr !== null && <circle key={i} cx={x(sample.time_s)} cy={y(snr)} r={i === index ? 4 : 1.7} />;
          })}
        </g>;
      })}
    </svg>
    <ul className="road-review-legend">
      {series.map(({ key, label }) => <li key={key}><i className={`road-key-${key}`} />{label}</li>)}
      <li><i className="road-key-threshold" />Coverage threshold ({threshold} dB)</li>
    </ul>
  </section>;
}
