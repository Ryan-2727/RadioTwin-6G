import { Activity, Download } from 'lucide-react';
import { CoverageMap } from './PropagationResults';
import { type AntennaPattern, type useRayTracing } from './rayTracing';

export function RayTracingResults({ solve, pattern, setPattern, rtReady }: {
  solve: ReturnType<typeof useRayTracing>;
  pattern: AntennaPattern;
  setPattern: (pattern: AntennaPattern) => void;
  rtReady: boolean;
}) {
  const { trace, pending, valid, stale, completed, error } = solve;
  const result = completed?.result;
  const status = pending ? 'Tracing…' : !valid ? 'Check inputs' : result ? 'Calculated'
    : error ? 'Trace failed' : stale ? 'Parameters changed' : 'Ready to trace';

  function download() {
    if (!completed) return;
    const url = URL.createObjectURL(new Blob([JSON.stringify(completed, null, 2)], { type: 'application/json' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = 'radiotwin-ray-tracing.json';
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 0);
  }

  return (
    <section className="panel propagation" aria-labelledby="ray-heading">
      <header className="panel-head">
        <h2 id="ray-heading"><Activity /> Ray tracing results</h2>
        <span className="solver-status" data-ready={!!result} role="status"
          aria-label="Ray tracing status">{status}</span>
      </header>
      <div className="propagation-body" aria-busy={pending}>
        <div>
          <p className="model-note">Sionna RT · Direct paths and one specular bounce · Concrete building bodies and ground</p>
          <div className="ray-actions">
            <label>TX antenna
              <select value={pattern} onChange={(event) => setPattern(event.target.value as AntennaPattern)}>
                <option value="iso">Isotropic</option>
                <option value="dipole">Vertical dipole</option>
              </select>
            </label>
            <button type="button" className="reset-button" disabled={!valid || !rtReady || pending} onClick={trace}>Trace paths</button>
            {completed && <button type="button" className="reset-button" onClick={download}><Download size={15} /> Download JSON</button>}
          </div>
          {!valid && <p className="propagation-note">Ray tracing accepts 1–100 GHz and −120 to 100 dBm.</p>}
          {!rtReady && <p className="propagation-note">Tracing paths requires an RT-capable backend.</p>}
          {error && <p className="propagation-error" role="alert">{error}</p>}
          {completed && result && (
            <>
              <div className="ray-summary">
                <span><strong>{result.paths.length}</strong> paths</span>
                <span>Incoherent path power <strong>{result.incoherent_power_dbm?.toFixed(2) ?? '—'} dBm</strong></span>
              </div>
              {result.paths.length > 0 ? (
                <div className="ray-table-scroll" tabIndex={0} aria-label="Scrollable CIR table">
                  <table className="ray-table" aria-label="Channel impulse response paths">
                    <thead><tr><th scope="col">Path</th><th scope="col">Delay (ns)</th>
                      <th scope="col">Gain (dB)</th><th scope="col">CIR real</th><th scope="col">CIR imaginary</th></tr></thead>
                    <tbody>
                      {result.paths.map((path, index) => (
                        <tr key={index}>
                          <th scope="row" className={path.kind === 'Direct' ? 'ray-direct' : 'ray-reflection'}>{path.kind} {index + 1}</th>
                          <td>{path.delay_ns.toFixed(2)}</td><td>{path.gain_db?.toFixed(2) ?? '—'}</td>
                          <td>{path.cir_real.toExponential(3)}</td><td>{path.cir_imag.toExponential(3)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : <p className="propagation-note">No direct or single-reflection path found for this link.</p>}
              <p className="propagation-note">Absolute delays · Complex baseband coefficients · Gain = 10 log₁₀ |h|² · Isotropic RX</p>
              <p className="propagation-note">{result.engine} · {result.variant} · Seed {result.seed}</p>
            </>
          )}
        </div>
        {completed && result && (
          result.coverage ? (
            <div>
              <CoverageMap coverage={result.coverage} positions={completed.inputs} />
              <p className="coverage-key">Cell-average RSS. Blank cells have no sampled contribution or fall within 1 m of TX.</p>
            </div>
          ) : <p className="propagation-note">Coverage needs an RX plane at a different height from TX.</p>
        )}
      </div>
    </section>
  );
}
