import {
  ArrowUpRight, Box, ClipboardList, Crosshair, Layers3, MapPin,
  Radio, RadioTower, RotateCcw,
} from 'lucide-react';
import { useEffect, useState, type FormEvent } from 'react';
import { version } from '../package.json';
import { Experiments } from './Experiments';
import { JointOfdm } from './JointOfdm';
import { OfdmSensing } from './OfdmSensing';
import { OfflineExperiments } from './OfflineExperiments';
import { PropagationResults } from './PropagationResults';
import { RayTracingResults } from './RayTracingResults';
import { RoadSensing } from './RoadSensing';
import { useRayTracing, type AntennaPattern, type RayTracingRequest } from './rayTracing';
import { SceneViewport } from './SceneViewport';
import { TrafficResults } from './TrafficResults';
import { trafficLane, trafficRoute, useTraffic } from './traffic';
import { axes, buildings, gridDivisions, heightLimit, initialPositions, nodes, sceneSize,
  type NodeId, type Position, type RoadScene, type View } from './sceneModel';

type Capabilities = {
  version: string; cpu_ready: boolean; rt_available: boolean;
  sionna_version: string | null; mitsuba_variant: string | null;
};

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
  const [mode, setMode] = useState<'free' | 'ray' | 'traffic' | 'experiments' | 'offline' | 'isac'>(() => {
    const requested = new URLSearchParams(window.location.search).get('mode');
    return requested === 'offline' || requested === 'isac' ? requested : 'free';
  });
  const [trafficTx, setTrafficTx] = useState(trafficRoute.default_tx_m);
  const [isacExperiment, setIsacExperiment] = useState<'single' | 'joint' | 'road'>(() => {
    const requested = new URLSearchParams(window.location.search).get('experiment');
    return requested === 'joint' || requested === 'road' ? requested : 'single';
  });
  const [txPattern, setTxPattern] = useState<AntennaPattern>('iso');
  const [configurationVersion, setConfigurationVersion] = useState(0);
  const [caps, setCaps] = useState<Capabilities | null | undefined>(undefined);
  const [roadScene, setRoadScene] = useState<RoadScene>();
  const isOffline = mode === 'offline';
  const isRoad = mode === 'isac' && isacExperiment === 'road';
  const showScene = !isOffline && mode !== 'isac';
  const [sceneMounted, setSceneMounted] = useState(showScene || isRoad);
  const rtReady = Boolean(caps?.rt_available);
  const capabilityText = isOffline ? 'Offline review' : caps === undefined ? 'Checking backend' :
    !caps?.cpu_ready ? 'Backend unavailable' : !rtReady ? 'CPU mode' :
      caps.mitsuba_variant?.startsWith('cuda_') ? 'CUDA RT mode' : 'RT mode';

  useEffect(() => {
    if (isOffline) return;
    const controller = new AbortController();
    void fetch('/api/capabilities', { signal: AbortSignal.any([controller.signal, AbortSignal.timeout(10000)]) })
      .then(async (response) => {
        if (!response.ok) throw new Error();
        setCaps(await response.json());
      })
      .catch(() => { if (!controller.signal.aborted) setCaps(null); });
    return () => controller.abort();
  }, [isOffline]);

  const node = nodes[selected];
  const NodeIcon = selected === 'tx' ? RadioTower : Radio;
  const frequencyHz = Number(frequency) * 1e9;
  const txPowerDbm = Number(power);
  const frequencyValid = Number.isFinite(frequencyHz) && frequencyHz > 0;
  const powerValid = power.trim() !== '' && Number.isFinite(txPowerDbm);
  const rayTracing = useRayTracing(positions, frequencyHz, powerValid ? txPowerDbm : null, txPattern, resetVersion);
  const traffic = useTraffic(trafficTx, frequencyHz, powerValid ? txPowerDbm : null, resetVersion);
  const isTraffic = mode === 'traffic';
  const vehiclePosition = traffic.sample?.position_m;
  const sceneRoad = isRoad ? roadScene ?? {
    positions: { tx: trafficRoute.default_tx_m, rx: trafficRoute.start_m }, scatterers: [],
  } : undefined;
  const visiblePositions = sceneRoad?.positions ?? (isTraffic ? {
    tx: trafficTx,
    rx: vehiclePosition ? { x: vehiclePosition[0], y: vehiclePosition[1], z: vehiclePosition[2] } : trafficRoute.start_m,
  } : positions);

  function switchMode(next: typeof mode) {
    setMode(next);
    traffic.pause();
    if (next !== 'offline' && (next !== 'isac' || isacExperiment === 'road')) setSceneMounted(true);
  }

  function loadExperimentBase({ tx, rx, frequency_hz, tx_power_dbm, tx_pattern }: RayTracingRequest) {
    setPositions({ tx, rx });
    setFrequency(String(frequency_hz / 1e9));
    setPower(String(tx_power_dbm));
    setTxPattern(tx_pattern);
    setConfigurationVersion((version) => version + 1);
  }

  function reset() {
    setPositions(initialPositions);
    setSelected('tx');
    setGrid(true);
    setView('perspective');
    setFrequency('3');
    setPower('30');
    setTxPattern('iso');
    setTrafficTx(trafficRoute.default_tx_m);
    traffic.seek(0);
    setResetVersion((version) => version + 1);
  }

  return (
    <>
      <header className="app-header">
        <div className="brand"><span className="brand-icon"><RadioTower size={22} /></span>
          <span>RadioTwin<span className="brand-accent">-6G</span></span>
        </div>
        <div className="header-context"><span /> Research workstation</div>
        <span className="backend-status" role="status" aria-label="Backend capability"
          data-rt={rtReady && !isOffline} title={!isOffline && caps ? [caps.mitsuba_variant,
            caps.sionna_version ? `Sionna RT ${caps.sionna_version}` : null, `API v${caps.version}`].filter(Boolean).join(' · ') : undefined}>
          {capabilityText}
        </span>
        <div className="header-version">v{version}</div>
      </header>
      <main>
        <div className="page-head">
          <div>
            <p className="section-kicker"><span /> {showScene ? 'SCENE WORKSPACE' : 'RESULTS WORKSPACE'}</p>
            <h1>{mode === 'isac' ? 'OFDM sensing' : mode === 'offline' ? 'Experiment records' : 'Urban intersection'}</h1>
            {showScene && <p className="page-description">Configure radio nodes in a procedural 3D street environment.</p>}
            {mode === 'isac' && <p className="page-description">Estimate range and radial velocity from a simulated monostatic echo.</p>}
          </div>
          <div className="workspace-actions">
            <div className="view-switch" role="group" aria-label="Workbench mode">
              <button type="button" aria-pressed={mode === 'free'} onClick={() => switchMode('free')}>Free space</button>
              <button type="button" aria-pressed={mode === 'ray'} onClick={() => switchMode('ray')}>Ray tracing</button>
              <button type="button" aria-pressed={isTraffic} onClick={() => switchMode('traffic')}>Traffic</button>
              <button type="button" aria-pressed={mode === 'experiments'} onClick={() => switchMode('experiments')}>Experiments</button>
              <button type="button" aria-pressed={mode === 'offline'} onClick={() => switchMode('offline')}>Offline</button>
              <button type="button" aria-pressed={mode === 'isac'} onClick={() => switchMode('isac')}>ISAC</button>
            </div>
            {showScene && <button type="button" className="reset-button" onClick={reset}><RotateCcw size={15} /> Reset scene</button>}
          </div>
        </div>
        {mode === 'isac' && <div className="view-switch isac-view-switch" role="group" aria-label="OFDM experiment">
          <button type="button" aria-pressed={isacExperiment === 'single'} onClick={() => setIsacExperiment('single')}>Single-target baseline</button>
          <button type="button" aria-pressed={isacExperiment === 'joint'} onClick={() => setIsacExperiment('joint')}>Joint OFDM</button>
          <button type="button" aria-pressed={isacExperiment === 'road'} onClick={() => {
            setIsacExperiment('road');
            setSceneMounted(true);
          }}>Road sensing</button>
        </div>}
        <div className={`workbench${isRoad ? ' road-scene' : ''}`} hidden={!showScene && !isRoad}>
          <aside className="panel objects-panel" aria-labelledby="objects-heading" hidden={!showScene}>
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
                      <span><strong>{nodes[id].id}</strong><small>{isTraffic && id === 'rx' ? 'Vehicle receiver' : nodes[id].name}</small></span>
                      <span className="selection-mark" />
                    </button>
                  );
                })}
              </div>
              {isTraffic && selected === 'rx' ? (
                <p className="propagation-note">Vehicle position follows the route sample.</p>
              ) : (
                <PositionEditor key={`${isTraffic}-${selected}-${resetVersion}-${configurationVersion}`} id={selected}
                  position={visiblePositions[selected]} apply={(position) => {
                    if (isTraffic) setTrafficTx(position);
                    else setPositions((current) => ({ ...current, [selected]: position }));
                  }} />
              )}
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
          {sceneMounted && <SceneViewport positions={visiblePositions} selected={selected}
            select={setSelected} grid={grid} setGrid={setGrid}
            view={view} setView={setView} resetVersion={resetVersion}
            lane={isTraffic || isRoad ? trafficLane : undefined} road={sceneRoad}
            paths={isTraffic ? traffic.sample?.paths : mode === 'ray' ? rayTracing.completed?.result.paths : undefined} />}
          <aside className="panel inspector" aria-labelledby="inspector-heading" hidden={!showScene}>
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
                  <dd data-testid={`inspector-${axis}`}>{visiblePositions[selected][axis]} <span>m</span></dd></div>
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
        {isTraffic && <TrafficResults traffic={traffic} rtReady={rtReady} />}
        {mode === 'ray' && <RayTracingResults solve={rayTracing} pattern={txPattern} setPattern={setTxPattern} rtReady={rtReady} />}
        {mode === 'free' && <PropagationResults positions={positions} frequencyHz={frequencyValid ? frequencyHz : null}
          txPowerDbm={powerValid ? txPowerDbm : null} />}
        <div hidden={mode !== 'experiments'}>
          <Experiments base={{ ...positions, frequency_hz: frequencyHz, tx_power_dbm: powerValid ? txPowerDbm : NaN,
            tx_pattern: txPattern }} loadBase={loadExperimentBase} rtReady={rtReady} />
        </div>
        <div hidden={mode !== 'offline'}><OfflineExperiments /></div>
        <div hidden={mode !== 'isac'}>
          <div hidden={isacExperiment !== 'single'}><OfdmSensing /></div>
          <div hidden={isacExperiment !== 'joint'}><JointOfdm positions={positions} pattern={txPattern} rtReady={rtReady} /></div>
          <div hidden={isacExperiment !== 'road'}><RoadSensing active={isRoad} rtReady={rtReady} onScene={setRoadScene} /></div>
        </div>
      </main>
    </>
  );
}
