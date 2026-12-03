import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { createCity, createSceneNode } from './city';
import { nodes, toThree, type NodeId, type Position, type Positions, type RoadScene, type View } from './sceneModel';
import { type RayPath } from './rayTracing';

export type Markers = Record<NodeId, HTMLButtonElement>;

export function createSceneRenderer(
  host: HTMLDivElement,
  labels: Markers,
  reportAvailability: (ready: boolean) => void,
) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  const canvas = renderer.domElement;
  canvas.tabIndex = 0;
  canvas.setAttribute('aria-label', '3D scene canvas. Arrow keys pan. Plus and minus zoom.');
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.75));
  host.append(canvas);

  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0x121d29, 0.0025);
  const camera = new THREE.PerspectiveCamera(42, 1, 0.5, 650);
  const controls = new OrbitControls(camera, canvas);
  controls.minDistance = 32;
  controls.maxDistance = 380;
  controls.maxPolarAngle = Math.PI / 2.05;
  controls.listenToKeyEvents(canvas);

  scene.add(new THREE.HemisphereLight(0xb9d6f2, 0x637385, 2.0));
  const sun = new THREE.DirectionalLight(0xe6f2ff, 2.25);
  sun.position.set(-55, 100, 65);
  scene.add(sun);

  const { city, grid } = createCity();
  scene.add(city);
  const sceneNodes = {
    tx: createSceneNode(nodes.tx.color, true),
    rx: createSceneNode(nodes.rx.color, false),
  };
  scene.add(sceneNodes.tx.root, sceneNodes.rx.root);
  const vehicle = new THREE.Group();
  const body = new THREE.Mesh(new THREE.BoxGeometry(4.5, 0.65, 1.85),
    new THREE.MeshLambertMaterial({ color: '#e88932' }));
  const cab = new THREE.Mesh(new THREE.BoxGeometry(2.05, 0.52, 1.56),
    new THREE.MeshLambertMaterial({ color: '#36505f' }));
  body.position.y = 0.68;
  cab.position.set(-0.3, 1.24, 0);
  vehicle.add(body, cab);
  vehicle.visible = false;
  sceneNodes.rx.root.add(vehicle);
  const laneGuide = new THREE.LineSegments(new THREE.BufferGeometry(),
    new THREE.LineBasicMaterial({ color: '#ffbb73', transparent: true, opacity: 0.82 }));
  laneGuide.visible = false;
  scene.add(laneGuide);
  const pathGroup = new THREE.Group();
  const pathMaterials = {
    Direct: new THREE.MeshBasicMaterial({ color: '#58dbe9' }),
    Reflection: new THREE.MeshBasicMaterial({ color: '#c198ff' }),
    Diffraction: new THREE.MeshBasicMaterial({ color: '#ffbb73' }),
  };
  scene.add(pathGroup);
  const roadRay = new THREE.Line(new THREE.BufferGeometry(),
    new THREE.LineDashedMaterial({ color: '#ed8b81', dashSize: 1.8, gapSize: 1.2, depthTest: false }));
  const staticReturns = new THREE.Points(new THREE.BufferGeometry(),
    new THREE.PointsMaterial({ color: '#d4b5ee', size: 3, sizeAttenuation: true }));
  roadRay.visible = staticReturns.visible = false;
  roadRay.renderOrder = 1;
  scene.add(roadRay, staticReturns);

  const nodeIds = ['tx', 'rx'] as const;
  const projected = new THREE.Vector3();
  let width = 0;
  let height = 0;
  let frame = 0;
  let available = true;

  function draw() {
    frame = 0;
    if (!available || width === 0 || height === 0) return;
    renderer.render(scene, camera);
    for (const id of nodeIds) {
      sceneNodes[id].marker.getWorldPosition(projected);
      projected.project(camera);
      labels[id].hidden = projected.z < -1 || projected.z > 1
        || Math.abs(projected.x) > 0.96 || Math.abs(projected.y) > 0.91;
      labels[id].style.left = `${(projected.x + 1) * width / 2}px`;
      labels[id].style.top = `${(1 - projected.y) * height / 2}px`;
    }
  }

  function requestDraw() {
    if (!frame) frame = requestAnimationFrame(draw);
  }

  function resize() {
    width = host.clientWidth;
    height = host.clientHeight;
    if (!width || !height) return;
    camera.aspect = width / height;
    camera.zoom = Math.min(1, camera.aspect / 1.33);
    camera.updateProjectionMatrix();
    renderer.setSize(width, height, false);
    requestDraw();
  }

  function setView(view: View) {
    if (view === 'top') {
      camera.position.set(0, 213, 0.01);
      controls.target.set(0, 0, 0);
    } else {
      camera.position.set(120, 151, 153);
      controls.target.set(0, 0, 0);
    }
    controls.update();
    requestDraw();
  }

  function setPositions(positions: Positions) {
    for (const id of nodeIds) {
      const [x, heightAboveGround, z] = toThree(positions[id]);
      const { root, mast, marker } = sceneNodes[id];
      root.position.set(x, 0, z);
      mast.position.y = heightAboveGround / 2;
      mast.scale.y = heightAboveGround;
      mast.visible = heightAboveGround > 0;
      marker.position.y = heightAboveGround;
    }
    requestDraw();
  }

  function clearPaths() {
    for (const segment of pathGroup.children) {
      if (segment instanceof THREE.Mesh) segment.geometry.dispose();
    }
    pathGroup.clear();
  }

  function setPaths(paths: RayPath[] = []) {
    clearPaths();
    for (const path of paths) {
      const points = path.vertices_m.map(([x, y, z]) => new THREE.Vector3(...toThree({ x, y, z })));
      for (let index = 1; index < points.length; index += 1) {
        const curve = new THREE.LineCurve3(points[index - 1], points[index]);
        const tube = new THREE.TubeGeometry(curve, 1, 0.19, 6, false);
        pathGroup.add(new THREE.Mesh(tube, pathMaterials[path.kind]));
      }
    }
    requestDraw();
  }

  function setLane(lane?: [Position, Position]) {
    vehicle.visible = laneGuide.visible = !!lane;
    if (lane) {
      laneGuide.geometry.setFromPoints(lane.map((point) =>
        new THREE.Vector3(...toThree({ ...point, z: 0.31 }))));
      laneGuide.geometry.computeBoundingSphere();
    }
    requestDraw();
  }

  function setRoad(road?: RoadScene) {
    roadRay.visible = road?.visible !== undefined;
    staticReturns.visible = Boolean(road?.scatterers.length);
    if (road) {
      roadRay.geometry.dispose();
      roadRay.geometry = new THREE.BufferGeometry().setFromPoints(
        [road.positions.tx, road.positions.rx].map((point) => new THREE.Vector3(...toThree(point))));
      roadRay.computeLineDistances();
      roadRay.material.color.set(road.visible ? '#58dbe9' : '#ed8b81');
      roadRay.material.gapSize = road.visible ? 0 : 1.2;
      roadRay.material.depthTest = Boolean(road.visible);
      staticReturns.geometry.dispose();
      staticReturns.geometry = new THREE.BufferGeometry().setFromPoints(
        road.scatterers.map((point) => new THREE.Vector3(...toThree(point))));
    }
    requestDraw();
  }

  function keyboardZoom(event: KeyboardEvent) {
    if (event.key !== '+' && event.key !== '=' && event.key !== '-') return;
    event.preventDefault();
    projected.copy(camera.position).sub(controls.target);
    const scale = event.key === '-' ? 1.15 : 1 / 1.15;
    projected.setLength(THREE.MathUtils.clamp(
      projected.length() * scale, controls.minDistance, controls.maxDistance,
    ));
    camera.position.copy(controls.target).add(projected);
    controls.update();
    requestDraw();
  }

  function loseContext(event: Event) {
    event.preventDefault();
    available = false;
    for (const id of nodeIds) labels[id].hidden = true;
    reportAvailability(false);
  }

  function restoreContext() {
    available = true;
    reportAvailability(true);
    requestDraw();
  }

  const observer = new ResizeObserver(resize);
  observer.observe(host);
  canvas.addEventListener('keydown', keyboardZoom);
  canvas.addEventListener('webglcontextlost', loseContext);
  canvas.addEventListener('webglcontextrestored', restoreContext);
  controls.addEventListener('change', requestDraw);
  resize();

  return {
    setView,
    setPositions,
    setPaths,
    setLane,
    setRoad,
    setGrid(visible: boolean) {
      grid.visible = visible;
      requestDraw();
    },
    dispose() {
      cancelAnimationFrame(frame);
      observer.disconnect();
      controls.dispose();
      canvas.removeEventListener('keydown', keyboardZoom);
      canvas.removeEventListener('webglcontextlost', loseContext);
      canvas.removeEventListener('webglcontextrestored', restoreContext);
      clearPaths();
      for (const material of Object.values(pathMaterials)) material.dispose();
      scene.traverse((object) => {
        if (object instanceof THREE.Mesh || object instanceof THREE.Line || object instanceof THREE.Points) {
          object.geometry.dispose();
          const materials = Array.isArray(object.material) ? object.material : [object.material];
          for (const material of materials) material.dispose();
        }
        if (object instanceof THREE.InstancedMesh) object.dispose();
      });
      renderer.dispose();
      canvas.remove();
    },
  };
}
