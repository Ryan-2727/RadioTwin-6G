import * as THREE from 'three';
import { buildingBase, buildings, gridDivisions, sceneSize } from './sceneModel';

const makeMaterial = (color: number) => new THREE.MeshLambertMaterial({ color });

export function createCity() {
  const city = new THREE.Group();
  const cube = new THREE.BoxGeometry();
  function box(
    material: THREE.Material,
    x: number, y: number, z: number,
    width: number, height: number, depth: number,
  ) {
    const mesh = new THREE.Mesh(cube, material);
    mesh.position.set(x, y, z);
    mesh.scale.set(width, height, depth);
    city.add(mesh);
  }
  const ground = makeMaterial(0x162634);
  const pavement = makeMaterial(0x455c6d);
  const asphalt = makeMaterial(0x1b2835);
  const stripe = makeMaterial(0x647b87);
  const roofDetail = makeMaterial(0x758a9a);
  const concrete = [0x61798d, 0x4b657c, 0x547686, 0x718295, 0x476476].map(makeMaterial);

  box(ground, 0, -1.45, 0, sceneSize, 2.9, sceneSize);
  box(asphalt, 0, 0.02, 0, sceneSize, 0.04, 18);
  for (const side of [-1, 1]) {
    box(asphalt, 0, 0.02, side * 40.5, 18, 0.04, 63);
    for (const direction of [-1, 1]) {
      box(pavement, 40.5 * side, 0.12, 40.5 * direction, 63, 0.24, 63);
      box(stripe, side * 42, 0.055, direction * 8.1, 59, 0.015, 0.11);
      box(stripe, direction * 8.1, 0.055, side * 42, 0.11, 0.015, 59);
    }
    for (let offset = 14; offset < 71; offset += 7) {
      box(stripe, side * offset, 0.06, 0, 3.1, 0.018, 0.14);
      box(stripe, 0, 0.06, side * offset, 0.14, 0.018, 3.1);
    }
    for (let lane = -6; lane <= 6; lane += 1.8) {
      box(stripe, side * 10.2, 0.062, lane, 1.3, 0.02, 0.6);
      box(stripe, lane, 0.062, side * 10.2, 0.6, 0.02, 1.3);
    }
  }

  const windowPositions: { x: number; y: number; z: number; angle: number }[] = [];
  buildings.forEach(([x, y, width, depth, height], index) => {
    const z = -y;
    const base = buildingBase;
    box(concrete[index % concrete.length], x, base + height / 2, z, width, height, depth);
    box(roofDetail, x, base + height + 0.22, z, width + 0.35, 0.44, depth + 0.35);
    box(pavement, x + width * 0.13, base + height + 0.82, z - depth * 0.13, width * 0.31, 1.2, depth * 0.23);

    for (let floor = 4; floor < height - 1; floor += 3.5) {
      for (const side of [-1, 1]) {
        for (let offset = 2; offset < width - 1; offset += 2.8) {
          windowPositions.push({ x: x - width / 2 + offset, y: base + floor,
            z: z + side * (depth / 2 + 0.02), angle: side === 1 ? 0 : Math.PI });
        }
        for (let offset = 2; offset < depth - 1; offset += 2.8) {
          windowPositions.push({ x: x + side * (width / 2 + 0.02), y: base + floor,
            z: z - depth / 2 + offset, angle: side * Math.PI / 2 });
        }
      }
    }
  });

  const windows = new THREE.InstancedMesh(
    new THREE.PlaneGeometry(1.45, 1.28),
    makeMaterial(0xffffff),
    windowPositions.length,
  );
  const instance = new THREE.Object3D();
  const darkGlass = new THREE.Color(0x293e51);
  const lightGlass = new THREE.Color(0x7894a2);
  windowPositions.forEach(({ x, y, z, angle }, index) => {
    instance.position.set(x, y, z);
    instance.rotation.y = angle;
    instance.updateMatrix();
    windows.setMatrixAt(index, instance.matrix);
    windows.setColorAt(index, index % 13 === 0 ? lightGlass : darkGlass);
  });
  city.add(windows);

  const grid = new THREE.GridHelper(sceneSize, gridDivisions, 0x66899f, 0x496275);
  grid.position.y = 0.27;
  grid.material.transparent = true;
  grid.material.opacity = 0.29;
  city.add(grid);
  return { city, grid };
}

export function createSceneNode(color: string, isTransmitter: boolean) {
  const root = new THREE.Group();
  const accent = new THREE.MeshBasicMaterial({ color });
  const mast = new THREE.Mesh(
    new THREE.CylinderGeometry(isTransmitter ? 0.28 : 0.14, isTransmitter ? 0.44 : 0.22, 1, 10),
    makeMaterial(isTransmitter ? 0x6f9caa : 0xa8896d),
  );
  root.add(mast);

  const marker = new THREE.Group();
  const ring = new THREE.Mesh(new THREE.TorusGeometry(isTransmitter ? 1.65 : 1.35, 0.13, 6, 28), accent);
  ring.rotation.x = Math.PI / 2;
  marker.add(ring);
  const point = new THREE.Mesh(new THREE.OctahedronGeometry(isTransmitter ? 0.9 : 0.75), accent);
  marker.add(point);
  root.add(marker);

  const pad = new THREE.Mesh(new THREE.RingGeometry(2.1, 2.3, 32), accent);
  pad.rotation.x = -Math.PI / 2;
  pad.position.y = 0.09;
  root.add(pad);
  return { root, mast, marker };
}
