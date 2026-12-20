import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import type { RoadJointRecord, RoadSite } from './RoadJointReview';

export type CorridorBuilding = { footprint_m: [number, number][]; height_m: number };
type Position = [number, number, number];

function enuToThree([east, north, up]: Position) {
  return new THREE.Vector3(east, up, -north);
}

export function RoadCorridor3D({ result, site, index, buildings, stations, parked }: {
  result: RoadJointRecord;
  site: RoadSite;
  index: number;
  buildings: CorridorBuilding[];
  stations: Record<RoadSite, Position | undefined>;
  parked: Position | undefined;
}) {
  const hostRef = useRef<HTMLDivElement>(null);
  const [view, setView] = useState<'perspective' | 'top'>('perspective');
  const [webglError, setWebglError] = useState(false);

  const dynamicRef = useRef<{
    updateSample: (sampleIndex: number, activeSite: RoadSite) => void;
    setCameraView: (next: 'perspective' | 'top') => void;
  } | null>(null);

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
    } catch {
      setWebglError(true);
      return;
    }
    setWebglError(false);

    const canvas = renderer.domElement;
    canvas.tabIndex = 0;
    canvas.setAttribute('aria-label', '3D OSM road corridor scene');
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
    host.append(canvas);

    const scene = new THREE.Scene();
    scene.background = new THREE.Color('#0d1620');
    scene.fog = new THREE.FogExp2(0x0d1620, 0.0014);

    const routePositions = result.samples.map((row) => row.vehicle_position_m);
    const routeVecs = routePositions.map(enuToThree);
    const center = routeVecs.reduce((acc, v) => acc.add(v), new THREE.Vector3()).divideScalar(Math.max(1, routeVecs.length));
    center.y = 0;

    let maxSpan = 60;
    for (const v of routeVecs) maxSpan = Math.max(maxSpan, v.distanceTo(center));
    const camera = new THREE.PerspectiveCamera(44, 1, 0.5, 1600);
    const controls = new OrbitControls(camera, canvas);
    controls.enableDamping = false;
    controls.minDistance = 18;
    controls.maxDistance = 680;
    controls.maxPolarAngle = Math.PI / 2.04;

    scene.add(new THREE.HemisphereLight(0xc2dcf5, 0x3b4d5e, 1.85));
    const sun = new THREE.DirectionalLight(0xeef6ff, 2.05);
    sun.position.set(center.x - 85, 160, center.z + 95);
    scene.add(sun);

    const disposables: { dispose: () => void }[] = [];
    const track = <T extends { dispose: () => void }>(item: T) => { disposables.push(item); return item; };

    const gridSize = Math.max(240, Math.ceil(maxSpan * 4 / 20) * 20);
    const groundGeo = track(new THREE.PlaneGeometry(gridSize * 1.4, gridSize * 1.4));
    const groundMat = track(new THREE.MeshLambertMaterial({ color: '#111d29' }));
    const ground = new THREE.Mesh(groundGeo, groundMat);
    ground.rotation.x = -Math.PI / 2;
    ground.position.set(center.x, -0.05, center.z);
    scene.add(ground);

    const grid = track(new THREE.GridHelper(gridSize, Math.min(48, Math.round(gridSize / 10)), 0x2f4659, 0x1d2d3b));
    grid.position.set(center.x, 0.01, center.z);
    scene.add(grid);

    if (buildings.length > 0) {
      const buildingMat = track(new THREE.MeshLambertMaterial({ color: '#2b3e4f', transparent: true, opacity: 0.92 }));
      const edgeMat = track(new THREE.LineBasicMaterial({ color: '#53738b', transparent: true, opacity: 0.65 }));
      const buildingGroup = new THREE.Group();
      for (const b of buildings) {
        if (b.footprint_m.length < 3 || b.height_m <= 0) continue;
        const shape = new THREE.Shape();
        b.footprint_m.forEach(([east, north], idx) => {
          if (idx === 0) shape.moveTo(east, north);
          else shape.lineTo(east, north);
        });
        shape.closePath();
        const geo = track(new THREE.ExtrudeGeometry(shape, { depth: b.height_m, bevelEnabled: false }));
        const mesh = new THREE.Mesh(geo, buildingMat);
        // Rotate (E, N, +Z_extrude) -> (E, +Y_up, -N), exact match to toThree().
        mesh.rotation.x = -Math.PI / 2;
        buildingGroup.add(mesh);
        const edgeGeo = track(new THREE.EdgesGeometry(geo, 22));
        const edges = new THREE.LineSegments(edgeGeo, edgeMat);
        edges.rotation.x = -Math.PI / 2;
        buildingGroup.add(edges);
      }
      scene.add(buildingGroup);
    }

    // Trajectory centerline
    const routeLineGeo = track(new THREE.BufferGeometry().setFromPoints(
      routeVecs.map((v) => new THREE.Vector3(v.x, 0.25, v.z)),
    ));
    const routeLineMat = track(new THREE.LineBasicMaterial({ color: '#8ab1c9' }));
    scene.add(new THREE.Line(routeLineGeo, routeLineMat));

    // Per-sample coverage spheres
    const dotGeo = track(new THREE.SphereGeometry(0.95, 10, 8));
    const coveredMat = track(new THREE.MeshBasicMaterial({ color: '#56d39a' }));
    const outageMat = track(new THREE.MeshBasicMaterial({ color: '#ed8b81' }));
    const sampleDots = routeVecs.map((v) => {
      const mesh = new THREE.Mesh(dotGeo, coveredMat);
      mesh.position.set(v.x, 0.55, v.z);
      scene.add(mesh);
      return mesh;
    });

    // Roadside stations A & B
    const stationBeacons: Partial<Record<RoadSite, THREE.Mesh>> = {};
    const activeStationMat = track(new THREE.MeshLambertMaterial({ color: '#58dbe9', emissive: '#164b56' }));
    const inactiveStationMat = track(new THREE.MeshLambertMaterial({ color: '#7a8f9e' }));
    const mastMat = track(new THREE.MeshBasicMaterial({ color: '#7a95a8' }));
    const beaconGeo = track(new THREE.BoxGeometry(2.4, 2.4, 2.4));
    for (const key of ['baseline', 'comparison'] as const) {
      const pos = stations[key];
      if (!pos) continue;
      const v = enuToThree(pos);
      const mastHeight = Math.max(1, v.y);
      const mastGeo = track(new THREE.CylinderGeometry(0.25, 0.35, mastHeight, 8));
      const mast = new THREE.Mesh(mastGeo, mastMat);
      mast.position.set(v.x, mastHeight / 2, v.z);
      scene.add(mast);
      const beacon = new THREE.Mesh(beaconGeo, key === site ? activeStationMat : inactiveStationMat);
      beacon.position.copy(v);
      scene.add(beacon);
      stationBeacons[key] = beacon;
    }

    // Moving vehicle mesh
    const vehicle = new THREE.Group();
    const carBody = new THREE.Mesh(track(new THREE.BoxGeometry(4.4, 1.1, 2.0)),
      track(new THREE.MeshLambertMaterial({ color: '#f09a44' })));
    carBody.position.y = 0.75;
    const carCab = new THREE.Mesh(track(new THREE.BoxGeometry(2.1, 0.75, 1.7)),
      track(new THREE.MeshLambertMaterial({ color: '#2b4555' })));
    carCab.position.set(-0.2, 1.55, 0);
    vehicle.add(carBody, carCab);
    scene.add(vehicle);

    // Parked target marker
    const parkedVec = parked ? enuToThree(parked) : undefined;
    if (parkedVec) {
      const parkedMesh = new THREE.Mesh(track(new THREE.OctahedronGeometry(1.7)),
        track(new THREE.MeshLambertMaterial({ color: '#ffbb73', emissive: '#4d3210' })));
      parkedMesh.position.set(parkedVec.x, Math.max(1.5, parkedVec.y), parkedVec.z);
      scene.add(parkedMesh);
    }

    // Dynamic sightlines (preallocated 2-vertex buffers to avoid per-sample GPU buffer allocation)
    const visibleLineMat = track(new THREE.LineBasicMaterial({ color: '#58dbe9' }));
    const blockedLineMat = track(new THREE.LineDashedMaterial({ color: '#ed8b81', dashSize: 2.6, gapSize: 1.8 }));
    const makeSightline = () => {
      const geo = track(new THREE.BufferGeometry());
      const pos = new THREE.BufferAttribute(new Float32Array(6), 3);
      const dist = new THREE.BufferAttribute(new Float32Array(2), 1);
      geo.setAttribute('position', pos);
      geo.setAttribute('lineDistance', dist);
      const line = new THREE.Line(geo, visibleLineMat);
      scene.add(line);
      return { line, pos, dist };
    };
    const updateSightline = (slot: ReturnType<typeof makeSightline>, start: THREE.Vector3, end: THREE.Vector3, visible: boolean) => {
      slot.line.visible = true;
      slot.pos.setXYZ(0, start.x, start.y, start.z);
      slot.pos.setXYZ(1, end.x, end.y, end.z);
      slot.pos.needsUpdate = true;
      slot.line.geometry.computeBoundingSphere();
      slot.dist.setX(0, 0);
      slot.dist.setX(1, start.distanceTo(end));
      slot.dist.needsUpdate = true;
      slot.line.material = visible ? visibleLineMat : blockedLineMat;
    };
    const vehicleSight = makeSightline();
    const parkedSight = makeSightline();

    const threshold = result.communication.coverage_threshold_db;
    let raf = 0;
    const render = () => {
      raf = 0;
      renderer.render(scene, camera);
    };
    const requestRender = () => {
      if (!raf) raf = requestAnimationFrame(render);
    };
    controls.addEventListener('change', requestRender);

    const setCameraView = (next: 'perspective' | 'top') => {
      const dist = Math.max(85, maxSpan * 2.15);
      controls.target.copy(center);
      if (next === 'top') {
        camera.position.set(center.x, dist * 1.45, center.z + 0.1);
      } else {
        camera.position.set(center.x - dist * 0.62, dist * 0.72, center.z + dist * 0.72);
      }
      controls.update();
      requestRender();
    };

    const updateSample = (sampleIndex: number, activeSite: RoadSite) => {
      const current = routeVecs[sampleIndex];
      vehicle.position.set(current.x, 0, current.z);
      const nextVec = routeVecs[Math.min(routeVecs.length - 1, sampleIndex + 1)];
      const prevVec = routeVecs[Math.max(0, sampleIndex - 1)];
      const dir = nextVec.clone().sub(prevVec);
      if (dir.lengthSq() > 1e-6) {
        vehicle.rotation.y = Math.atan2(-dir.z, dir.x);
      }

      result.samples.forEach((row, i) => {
        const snr = row[activeSite].snr_db;
        const ok = snr !== null && snr >= threshold;
        sampleDots[i].material = ok ? coveredMat : outageMat;
        sampleDots[i].scale.setScalar(i === sampleIndex ? 1.85 : 1.0);
      });

      for (const key of ['baseline', 'comparison'] as const) {
        if (stationBeacons[key]) {
          stationBeacons[key]!.material = key === activeSite ? activeStationMat : inactiveStationMat;
        }
      }

      const activePos = stations[activeSite];
      const [vehTarget, parkTarget] = result.samples[sampleIndex][activeSite].sensing.targets;
      if (activePos) {
        const txVec = enuToThree(activePos);
        updateSightline(vehicleSight, txVec, current, vehTarget.direct_visible);
        if (parkedVec) {
          updateSightline(parkedSight, txVec, parkedVec, parkTarget.direct_visible);
        } else {
          parkedSight.line.visible = false;
        }
      } else {
        vehicleSight.line.visible = false;
        parkedSight.line.visible = false;
      }
      requestRender();
    };

    dynamicRef.current = { updateSample, setCameraView };

    const resize = () => {
      const w = host.clientWidth;
      const h = host.clientHeight;
      if (!w || !h) return;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h, false);
      render();
    };
    const observer = new ResizeObserver(resize);
    observer.observe(host);
    setCameraView(view);
    updateSample(index, site);
    resize();

    return () => {
      dynamicRef.current = null;
      if (raf) cancelAnimationFrame(raf);
      observer.disconnect();
      controls.dispose();
      disposables.forEach((item) => item.dispose());
      renderer.dispose();
      canvas.remove();
    };
    // Rebuild 3D geometry only when the loaded record or OSM building set changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [result.id, buildings]);

  useEffect(() => {
    dynamicRef.current?.updateSample(index, site);
  }, [index, site]);

  useEffect(() => {
    dynamicRef.current?.setCameraView(view);
  }, [view]);

  if (webglError) {
    return <p className="model-note">WebGL unavailable for 3D corridor view; switch back to 2D ENU.</p>;
  }

  return <div className="road-3d-wrap">
    <div className="road-3d-controls" role="group" aria-label="3D corridor camera controls">
      <button type="button" className={view === 'perspective' ? 'active' : ''} onClick={() => setView('perspective')}>Perspective</button>
      <button type="button" className={view === 'top' ? 'active' : ''} onClick={() => setView('top')}>Top</button>
      <button type="button" onClick={() => dynamicRef.current?.setCameraView(view)}>Reset camera</button>
    </div>
    <div ref={hostRef} className="road-3d-canvas" />
  </div>;
}
