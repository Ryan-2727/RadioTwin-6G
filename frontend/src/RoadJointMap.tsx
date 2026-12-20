import { useRef, useState, type ChangeEvent, type MouseEvent } from 'react';
import { isRecord } from './experiment';
import { RoadCorridor3D, type CorridorBuilding } from './RoadCorridor3D';
import type { RoadJointRecord, RoadSite } from './RoadJointReview';

type Point = [number, number];
type Position = [number, number, number];
type Footprint = Point[];

const finite = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value);
const isPosition = (value: unknown): value is Position => Array.isArray(value) && value.length === 3 && value.every(finite);
const isFootprint = (value: unknown): value is Footprint => Array.isArray(value) && value.length >= 3
  && value.every((point) => Array.isArray(point) && point.length === 2 && point.every(finite));

async function readBuildings(file: File, result: RoadJointRecord): Promise<CorridorBuilding[]> {
  const bytes = await file.arrayBuffer();
  const map: unknown = JSON.parse(new TextDecoder().decode(bytes));
  if (!globalThis.crypto?.subtle) throw new Error('Map verification requires a secure browser context (HTTPS or localhost).');
  const digest = await crypto.subtle.digest('SHA-256', bytes);
  const sha256 = Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, '0')).join('');
  if (sha256 !== result.source_sha256) throw new Error('Map SHA-256 does not match this road result.');

  if (!isRecord(map) || !Array.isArray(map.buildings)) throw new Error('Invalid corridor map: expected a buildings array.');
  if (map.dataset_id !== result.configuration.dataset_id || map.axes !== result.axes) {
    throw new Error('Map dataset ID or ENU axes do not match this road result.');
  }
  const stations = result.configuration.stations_m;
  if (!Array.isArray(stations) || stations.length === 0 || !Array.isArray(map.stations_m)
    || map.stations_m.length !== stations.length || !map.stations_m.every((station, index) =>
      isPosition(station) && isPosition(stations[index]) && station.every((coordinate, axis) => coordinate === stations[index][axis]))) {
    throw new Error('Map stations do not match this road result.');
  }
  return map.buildings.map((building) => {
    if (!isRecord(building) || !isFootprint(building.footprint_m) || !finite(building.height_m) || building.height_m <= 0) {
      throw new Error('Invalid corridor map building footprint.');
    }
    return { footprint_m: building.footprint_m, height_m: building.height_m };
  });
}

const width = 500;
const height = 400;
const emptyBuildings: CorridorBuilding[] = [];

function projectENU(points: readonly (Point | Position)[]) {
  let minE = Infinity, minN = Infinity, maxE = -Infinity, maxN = -Infinity;
  for (const [east, north] of points) {
    minE = Math.min(minE, east);
    maxE = Math.max(maxE, east);
    minN = Math.min(minN, north);
    maxN = Math.max(maxN, north);
  }
  const scale = Math.min((width - 56) / Math.max(1, maxE - minE), (height - 92) / Math.max(1, maxN - minN));
  const centreE = minE + (maxE - minE) / 2;
  const centreN = minN + (maxN - minN) / 2;
  const point = ([east, north]: Point | Position): Point => [
    width / 2 + (east - centreE) * scale, (height - 40) / 2 - (north - centreN) * scale,
  ];
  return { point, scale };
}

export function RoadJointMap({ result, site, index, onSelect }: {
  result: RoadJointRecord; site: RoadSite; index: number; onSelect: (index: number) => void;
}) {
  const [overlay, setOverlay] = useState<{ filename: string; buildings: CorridorBuilding[] }>();
  const [viewMode, setViewMode] = useState<'2d' | '3d'>('2d');
  const [error, setError] = useState('');
  const request = useRef(0);

  async function openMap(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    const current = ++request.current;
    setOverlay(undefined);
    setError('');
    try {
      const buildings = await readBuildings(file, result);
      if (current === request.current) setOverlay({ filename: file.name, buildings });
    } catch (failure) {
      if (current === request.current) setError(failure instanceof SyntaxError ? 'This map file is not valid JSON.'
        : failure instanceof Error ? failure.message : 'Unable to open the corridor map.');
    }
  }

  const { stations_m, baseline_site_index, comparison_site_index } = result.configuration;
  const stationAt = (value: unknown, fallback: number) => {
    const station: unknown = Array.isArray(stations_m) ? stations_m[typeof value === 'number' ? value : fallback] : undefined;
    return isPosition(station) ? station : undefined;
  };
  const stations = { baseline: stationAt(baseline_site_index, 0), comparison: stationAt(comparison_site_index, 1) };
  const sample = result.samples[index];
  const [vehicleTarget, parkedTarget] = sample[site].sensing.targets;
  const parked = isPosition(parkedTarget.position_m) ? parkedTarget.position_m : undefined;
  const route = result.samples.map((row) => row.vehicle_position_m);
  const buildings = overlay?.buildings ?? emptyBuildings;
  const footprints = buildings.map((building) => building.footprint_m);
  const { point, scale } = projectENU([...route, ...Object.values(stations).filter((station) => station !== undefined),
    ...(parked ? [parked] : []), ...footprints.flat()]);
  const routePoints = route.map(point);
  const hitRadius = 5;
  const dotRadius = 2.2;
  const parkedPoint = parked && point(parked);
  const station = stations[site];
  const stationPoint = station && point(station);
  const scaleTarget = 90 / scale;
  const scaleUnit = 10 ** Math.floor(Math.log10(scaleTarget));
  const scaleMetres = (scaleTarget >= 5 * scaleUnit ? 5 : scaleTarget >= 2 * scaleUnit ? 2 : 1) * scaleUnit;
  const threshold = result.communication.coverage_threshold_db;
  const coverage = (snr: number | null) => snr !== null && snr >= threshold ? 'Covered' : 'Outage';
  const links = [
    { name: 'Vehicle', end: routePoints[index], visible: vehicleTarget.direct_visible },
    { name: 'Parked target', end: parkedPoint, visible: parkedTarget.direct_visible },
  ];

  function selectPoint(event: MouseEvent<SVGGElement>, fallback: number) {
    const transform = event.currentTarget.ownerSVGElement?.getScreenCTM();
    if (!event.detail || !transform) return onSelect(fallback);
    // Nearby samples can share a touch area when the map is fitted to the full corridor.
    const cursor = new DOMPoint(event.clientX, event.clientY).matrixTransform(transform.inverse());
    let nearest = fallback;
    let distance = Infinity;
    routePoints.forEach(([x, y], candidate) => {
      const delta = (cursor.x - x) ** 2 + (cursor.y - y) ** 2;
      if (delta < distance) {
        nearest = candidate;
        distance = delta;
      }
    });
    onSelect(nearest);
  }

  return <section className="road-review-plot">
    <div className="road-map-head">
      <h3>Road corridor ENU view</h3>
      <div className="road-view-toggle" role="group" aria-label="Corridor display mode">
        <button type="button" aria-pressed={viewMode === '2d'} onClick={() => setViewMode('2d')}>2D ENU</button>
        <button type="button" aria-pressed={viewMode === '3d'} onClick={() => setViewMode('3d')}>3D scene</button>
      </div>
    </div>
    {viewMode === '3d'
      ? <RoadCorridor3D result={result} site={site} index={index} buildings={buildings} stations={stations} parked={parked} />
      : <svg viewBox={`0 0 ${width} ${height}`} aria-label="Road corridor ENU view">
      <g aria-label="OSM building footprints">
        {footprints.map((footprint, i) => <polygon className="road-map-building" key={i} points={footprint.map(point).join(' ')} />)}
      </g>
      <polyline className="road-map-route" points={routePoints.join(' ')} />
      {stationPoint && links.map(({ name, end, visible }) => end && <line key={name}
        className={visible ? 'road-map-visible' : 'road-map-blocked'} x1={stationPoint[0]} y1={stationPoint[1]} x2={end[0]} y2={end[1]}>
        <title>{name} · {visible ? 'Direct visible' : 'Blocked'}</title>
      </line>)}
      {Object.entries(stations).map(([key, position]) => {
        if (!position) return null;
        const [x, y] = point(position);
        const label = key === 'baseline' ? 'A' : 'B';
        return <g key={key} className="road-map-station" data-active={key === site} aria-label={`Station ${label}`}>
          <rect x={x - 5} y={y - 5} width="10" height="10" rx="1" />
          <text x={x + 9} y={y + (label === 'A' ? -8 : 15)}>{label}</text>
        </g>;
      })}
      {parkedPoint && <rect className="road-map-parked" aria-label="Parked target" width="9" height="9"
        transform={`translate(${parkedPoint.join(' ')}) rotate(45) translate(-4.5 -4.5)`} />}
      {routePoints.map(([x, y], i) => {
        const status = coverage(result.samples[i][site].snr_db);
        return <g key={i} role="button" tabIndex={0} aria-label={`Road sample ${i + 1} · ${status}`}
          aria-current={i === index ? 'step' : undefined} className="road-map-point" data-covered={status === 'Covered'}
          onClick={(event) => selectPoint(event, i)} onKeyDown={(event) => {
            if (event.key === 'Enter' || event.key === ' ') {
              event.preventDefault();
              onSelect(i);
            }
          }}>
          <circle cx={x} cy={y} r={hitRadius} fill="transparent" />
          <circle className="road-map-dot" cx={x} cy={y} r={i === index ? 3.5 : dotRadius} />
        </g>;
      })}
      <circle className="road-map-selected" cx={routePoints[index][0]} cy={routePoints[index][1]} r="7.5" />
      <g className="road-map-axes">
        <path d="M24 374V336m-4 5 4-5 4 5 M24 374H67m-5-4 5 4-5 4" />
        <text x="36" y="346">North (m)</text><text x="74" y="379">East (m)</text>
        <path d={`M${474 - scaleMetres * scale} 369v5H474v-5`} />
        <text x={474 - scaleMetres * scale / 2} y="365" textAnchor="middle">{Number(scaleMetres.toPrecision(2))} m</text>
      </g>
    </svg>}
    <ul className="road-review-legend">
      <li><i className="road-key-covered" />Covered</li><li><i className="road-key-outage" />Outage</li>
      <li><i className="road-key-parked" />Parked target</li><li><i className="road-key-station" />Station A / B</li>
      <li><i className="road-key-visible" />Direct visible</li><li><i className="road-key-blocked" />Blocked</li>
      {overlay && <li><i className="road-key-building" />OSM building</li>}
    </ul>
    <p className="model-note">{stationPoint ? links.filter(({ end }) => end)
      .map(({ name, visible }) => `${name} · ${visible ? 'Direct visible' : 'Blocked'}`).join(' / ') : 'Station coordinates unavailable for this site.'}</p>
    {result.scene_id === 'osm-road-corridor' && <>
      <div className="ray-actions experiment-controls">
        <label>Open corridor map JSON<input type="file" accept=".json,application/json" onChange={openMap} /></label>
      </div>
      {error && <p className="propagation-error" role="alert">{error}</p>}
      {overlay && <p className="model-note record-name" role="status">{overlay.filename} · {footprints.length} building footprints verified</p>}
    </>}
  </section>;
}
