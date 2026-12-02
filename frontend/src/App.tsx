import {
  ArrowUpRight, Box, ClipboardList, Crosshair, Layers3, MapPin,
  Radio, RadioTower, RotateCcw,
} from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { PropagationResults } from './PropagationResults';
import { RayTracingResults } from './RayTracingResults';
import { useRayTracing, type AntennaPattern } from './rayTracing';
import { SceneViewport } from './SceneViewport';
import { axes, buildings, gridDivisions, heightLimit, initialPositions, nodes, sceneSize,
  type NodeId, type Position, type View } from './sceneModel';

function PositionEditor({ id, position, apply }: {
  id: NodeId;
  position: Position;
  apply: (position: Position) => void;
}) {
  const [draft, setDraft] = useState({
    x: String(position.x), y: String(position.y), z: String(position.z),
  });
  const [error, setError] = useState('');
  const [saved, setSaved] = useState(false);
  const half = sceneSize / 2;

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const next = { x: Number(draft.x), y: Number(draft.y), z: Number(draft.z) };
    const invalid = axes.find((axis) =>
      !draft[axis].trim() || !Number.isFinite(next[axis])
      || (axis === 'z' ? next.z < 0 || next.z > heightLimit : Math.abs(next[axis]) > half));
    if (invalid) {
      setError(invalid === 'z' ? `Z must be between 0 and ${heightLimit} m.`
        : `${invalid.toUpperCase()} must be between −${half} and ${half} m.`);
      event.currentTarget.querySelector<HTMLInputElement>(`#position-${invalid}`)?.focus();
      return;
    }
    apply(next);
    setError('');
    setSaved(true);
  }

  return (
    <form className="position-form" aria-label={`Edit ${nodes[id].id} position`} noValidate onSubmit={submit}>
      <div className="form-title"><h3>Position</h3><span>METERS</span></div>
      {axes.map((axis) => (
        <label className="coordinate-row" key={axis} htmlFor={`position-${axis}`}>
          <span className={`axis-letter ${axis}`}>{axis.toUpperCase()}</span>
          <input id={`position-${axis}`} aria-label={`${axis.toUpperCase()} coordinate (m)`}
            type="number" step="any" required
            min={axis === 'z' ? 0 : -half} max={axis === 'z' ? heightLimit : half}
            value={draft[axis]} onChange={(event) => {
              setDraft({ ...draft, [axis]: event.target.value });
              setError('');
              setSaved(false);
            }} />
          <span className="unit">m</span>
        </label>
      ))}
      <button className="apply-button" type="submit">Apply position <ArrowUpRight size={15} /></button>
      {error && <p className="form-error" role="alert">{error}</p>}
      {saved && <p className="form-success" role="status">Position updated.</p>}
    </form>
  );
}

export function App() {
  const [positions, setPositions] = useState(initialPositions);
  const [selected, setSelected] = useState<NodeId>('tx');
  const [grid, setGrid] = useState(true);
  const [view, setView] = useState<View>('perspective');
  const [resetVersion, setResetVersion] = useState(0);
  const [frequency, setFrequency] = useState('3');
  const [power, setPower] = useState('30');
  const [rayMode, setRayMode] = useState(false);
  const [txPattern, setTxPattern] = useState<AntennaPattern>('iso');
  const node = nodes[selected];
  const NodeIcon = selected === 'tx' ? RadioTower : Radio;
  const frequencyHz = Number(frequency) * 1e9;
  const txPowerDbm = Number(power);
  const frequencyValid = Number.isFinite(frequencyHz) && frequencyHz > 0;
  const powerValid = power.trim() !== '' && Number.isFinite(txPowerDbm);
  const rayTracing = useRayTracing(positions, frequencyHz, powerValid ? txPowerDbm : null, txPattern, resetVersion);

  function reset() {
    setPositions(initialPositions);
    setSelected('tx');
    setGrid(true);
    setView('perspective');
    setFrequency('3');
    setPower('30');
    setTxPattern('iso');
    setResetVersion((version) => version + 1);
  }

  return (
    <>
      <header className="app-header">
        <div className="brand"><span className="brand-icon"><RadioTower size={22} /></span>
          <span>RadioTwin<span className="brand-accent">-6G</span></span>
        </div>
        <div className="header-context"><span /> Research workstation</div>
        <div className="header-version">v0.3.0</div>
      </header>
      <main>
        <div className="page-head">
          <div>
            <p className="section-kicker"><span /> SCENE WORKSPACE</p>
            <h1>Urban intersection</h1>
            <p className="page-description">Configure radio nodes in a procedural 3D street environment.</p>
          </div>
          <div className="workspace-actions">
            <div className="view-switch" role="group" aria-label="Propagation model">
              <button type="button" aria-pressed={!rayMode} onClick={() => setRayMode(false)}>Free space</button>
              <button type="button" aria-pressed={rayMode} onClick={() => setRayMode(true)}>Ray tracing</button>
            </div>
            <button type="button" className="reset-button" onClick={reset}><RotateCcw size={15} /> Reset scene</button>
          </div>
        </div>
        <div className="workbench">
          <aside className="panel objects-panel" aria-labelledby="objects-heading">
            <header className="panel-head"><h2 id="objects-heading"><Layers3 /> Scene objects</h2></header>
            <div className="objects-body">
              <div className="environment"><Box size={17} /><div>
                <strong>Urban intersection</strong><small>Procedural geometry</small>
              </div></div>
              <div className="node-list" role="group" aria-label="Radio nodes">
                {(['tx', 'rx'] as const).map((id) => {
                  const Icon = id === 'tx' ? RadioTower : Radio;
                  return (
                    <button key={id} type="button" aria-pressed={selected === id}
                      className={`object-button ${id}`} onClick={() => setSelected(id)}>
                      <span className="object-icon"><Icon size={18} /></span>
                      <span><strong>{nodes[id].id}</strong><small>{nodes[id].name}</small></span>
                      <span className="selection-mark" />
                    </button>
                  );
                })}
              </div>
              <PositionEditor key={`${selected}-${resetVersion}`} id={selected}
                position={positions[selected]} apply={(position) => {
                  setPositions((current) => ({ ...current, [selected]: position }));
                }} />
              <fieldset className="radio-settings">
                <legend>Transmitter settings</legend>
                <label className="radio-row">
                  <span>Frequency</span>
                  <input type="number" aria-label="Carrier frequency (GHz)" min={0} step="any" required
                    aria-invalid={!frequencyValid} aria-describedby={frequencyValid ? undefined : 'frequency-error'}
                    value={frequency} onChange={(event) => setFrequency(event.target.value)} />
                  <span className="unit">GHz</span>
                </label>
                <label className="radio-row">
                  <span>TX power</span>
                  <input type="number" aria-label="Transmit power (dBm)" step="any" required
                    aria-invalid={!powerValid} aria-describedby={powerValid ? undefined : 'power-error'}
                    value={power} onChange={(event) => setPower(event.target.value)} />
                  <span className="unit">dBm</span>
                </label>
                {!frequencyValid && <p className="form-error" id="frequency-error">Enter a positive frequency.</p>}
                {!powerValid && <p className="form-error" id="power-error">Enter a transmit power.</p>}
              </fieldset>
            </div>
          </aside>
          <SceneViewport positions={positions} selected={selected}
            select={setSelected} grid={grid} setGrid={setGrid}
            view={view} setView={setView} resetVersion={resetVersion}
            paths={rayMode ? rayTracing.completed?.result.paths : undefined} />
          <aside className="panel inspector" aria-labelledby="inspector-heading">
            <header className="panel-head"><h2 id="inspector-heading"><ClipboardList /> Inspector</h2></header>
            <div className="inspector-body">
              <div className="inspector-title"><h3>Selected node</h3><MapPin size={14} /></div>
              <div className={`selected-node ${selected}`}>
                <span className="object-icon"><NodeIcon size={22} /></span>
                <div><strong>{node.id}</strong><small>{node.role}</small></div>
              </div>
              <dl className="data-list" aria-label="Selected node position">
                {axes.map((axis) => (
                  <div key={axis}><dt>{axis === 'z' ? 'Z · Height' : `${axis.toUpperCase()} position`}</dt>
                  <dd data-testid={`inspector-${axis}`}>{positions[selected][axis]} <span>m</span></dd></div>
                ))}
              </dl>
              <div className="scene-data">
                <div className="inspector-title"><h3>Scene details</h3><Crosshair size={14} /></div>
                <dl className="data-list">
                  <div><dt>Footprint</dt><dd>{sceneSize} × {sceneSize} <span>m</span></dd></div>
                  <div><dt>Buildings</dt><dd>{buildings.length}</dd></div>
                  <div><dt>Grid spacing</dt><dd>{sceneSize / gridDivisions} <span>m</span></dd></div>
                </dl>
              </div>
            </div>
          </aside>
        </div>
        {rayMode ? <RayTracingResults solve={rayTracing} pattern={txPattern} setPattern={setTxPattern} />
          : <PropagationResults positions={positions} frequencyHz={frequencyValid ? frequencyHz : null}
            txPowerDbm={powerValid ? txPowerDbm : null} />}
      </main>
    </>
  );
}
