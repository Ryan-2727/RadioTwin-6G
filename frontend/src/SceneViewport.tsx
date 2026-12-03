import { Box, Crosshair, Grid2X2, Maximize, Square } from 'lucide-react';
import { useEffect, useRef, useState, type CSSProperties } from 'react';
import { nodes, type NodeId, type Position, type Positions, type RoadScene, type View } from './sceneModel';
import { type RayPath } from './rayTracing';
import { createSceneRenderer } from './sceneRenderer';

type Props = {
  positions: Positions;
  selected: NodeId;
  select: (id: NodeId) => void;
  grid: boolean;
  setGrid: (visible: boolean) => void;
  view: View;
  setView: (view: View) => void;
  resetVersion: number;
  paths?: RayPath[];
  lane?: [Position, Position];
  road?: RoadScene;
};

export function SceneViewport({ positions, selected, select, grid, setGrid, view, setView, resetVersion, paths, lane, road }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const txLabel = useRef<HTMLButtonElement>(null);
  const rxLabel = useRef<HTMLButtonElement>(null);
  const renderer = useRef<ReturnType<typeof createSceneRenderer> | null>(null);
  const [ready, setReady] = useState<boolean | null>(null);

  useEffect(() => {
    try {
      renderer.current = createSceneRenderer(
        host.current!, { tx: txLabel.current!, rx: rxLabel.current! }, setReady,
      );
      setReady(true);
    } catch {
      setReady(false);
    }
    return () => {
      renderer.current?.dispose();
      renderer.current = null;
    };
  }, []);

  useEffect(() => { renderer.current?.setPositions(positions); }, [positions]);
  useEffect(() => { renderer.current?.setGrid(grid); }, [grid]);
  useEffect(() => { renderer.current?.setPaths(paths); }, [paths]);
  useEffect(() => { renderer.current?.setLane(lane); }, [lane]);
  useEffect(() => { renderer.current?.setRoad(road); }, [road]);
  useEffect(() => {
    renderer.current?.setView(view);
  }, [view, resetVersion]);

  return (
    <section className="panel viewport" aria-labelledby="viewport-heading">
      <header className="panel-head viewport-head">
        <h2 id="viewport-heading"><Box /> Scene viewport</h2>
        <div className="view-switch" role="group" aria-label="Camera presets">
          <button type="button" aria-pressed={view === 'perspective'} disabled={ready !== true}
            onClick={() => setView('perspective')}><Box /> Perspective</button>
          <button type="button" aria-pressed={view === 'top'} disabled={ready !== true}
            onClick={() => setView('top')}><Square /> Top</button>
        </div>
      </header>
      <div className="viewport-body" data-testid="viewport" data-ready={ready === true}>
        <div className="canvas-host" ref={host} />
        {ready === true && (
          <>
            <div className="viewport-caption"><span className="live-dot" /> WEBGL 2 <span> / </span> 3D SCENE</div>
            {(lane || !!paths?.length) && (
              <div className="path-legend" aria-label="Path legend">
                {lane && <span className="vehicle-legend">Vehicle route</span>}
                {!!paths?.length && <><span className="ray-direct">Direct</span><span className="ray-reflection">Reflection</span></>}
                {paths?.some((path) => path.kind === 'Diffraction') && <span className="vehicle-legend">Diffraction</span>}
                {road?.visible !== undefined && <span className={road.visible ? 'ray-direct' : 'road-blocked'}>
                  {road.visible ? 'Direct line of sight' : 'Blocked line of sight'}</span>}
                {!!road?.scatterers.length && <span className="ray-reflection">Static clutter</span>}
              </div>
            )}
            <div className="viewport-tools" role="group" aria-label="Viewport tools">
              <button type="button" aria-label="Show ground grid" aria-pressed={grid}
                title="Show ground grid" onClick={() => setGrid(!grid)}><Grid2X2 /></button>
              <button type="button" aria-label="Frame scene" title="Frame scene"
                onClick={() => renderer.current?.setView(view)}><Maximize /></button>
            </div>
          </>
        )}
        {(['tx', 'rx'] as const).map((id) => {
          const label = road ? (id === 'tx' ? 'Radar' : 'Vehicle') : nodes[id].id;
          return (
            <button key={id} ref={id === 'tx' ? txLabel : rxLabel} type="button"
              className="node-label" style={{ '--node-color': nodes[id].color } as CSSProperties}
              aria-label={`Select ${label} in viewport`} aria-pressed={selected === id}
              hidden={ready !== true} onClick={() => select(id)}>
              <span />{label}
            </button>
          );
        })}
        {ready === false && (
          <div className="scene-error" role="alert">
            <Box size={25} />
            <strong>3D viewport unavailable</strong>
            <p>A browser with WebGL 2 is required. You can still edit node coordinates.</p>
          </div>
        )}
        {ready === true && (
          <div className="axis-key" aria-label="X east, Y north, Z up">
            <Crosshair size={14} aria-hidden="true" />
            <span><b>X</b> East</span><span><b>Y</b> North</span><span><b>Z</b> Up</span>
          </div>
        )}
      </div>
      <footer className="viewport-footer">
        <span><b>Drag</b> Orbit</span><span><b>Scroll</b> Zoom</span><span><b>Right drag</b> Pan</span>
        <span className="touch-guide">Drag to orbit · Pinch to zoom · Two fingers to pan</span>
      </footer>
    </section>
  );
}
