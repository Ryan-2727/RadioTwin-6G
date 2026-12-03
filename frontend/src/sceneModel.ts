import urbanGeometry from '@scenes/urbanGeometry.json';

export const sceneSize = 144;
export const gridDivisions = 24;
export const heightLimit = 60;

export const axes = ['x', 'y', 'z'] as const;
export type Axis = (typeof axes)[number];
export type Position = Record<Axis, number>;
export type NodeId = 'tx' | 'rx';
export type Positions = Record<NodeId, Position>;
export type View = 'perspective' | 'top';
export type RoadScene = { positions: Positions; visible?: boolean; scatterers: Position[] };

export function fromTuple([x, y, z]: [number, number, number]): Position {
  return { x, y, z };
}

export const nodes = {
  tx: { id: 'TX-01', name: 'Base station', role: 'Transmitter', color: '#58dbe9' },
  rx: { id: 'RX-01', name: 'Street receiver', role: 'Receiver', color: '#ffbb73' },
};

export const initialPositions: Positions = {
  tx: { x: -30, y: -12, z: 18 },
  rx: { x: 3, y: 4, z: 2 },
};

export function toThree({ x, y, z }: Position): [number, number, number] {
  return [x, z, -y];
}

// Footprints and heights in meters. Each row is x, y, width, depth, height.
export const buildings = urbanGeometry.buildings;
export const buildingBase = urbanGeometry.building_base_m;
