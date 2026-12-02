export const sceneSize = 144;
export const gridDivisions = 24;
export const heightLimit = 60;

export const axes = ['x', 'y', 'z'] as const;
export type Axis = (typeof axes)[number];
export type Position = Record<Axis, number>;
export type NodeId = 'tx' | 'rx';
export type Positions = Record<NodeId, Position>;
export type View = 'perspective' | 'top';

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
export const buildings = [
  [-58, 48, 16, 24, 28], [-35, 48, 19, 24, 43], [-16, 53, 12, 22, 31],
  [-56, 21, 22, 20, 22], [-27, 20, 24, 15, 33],
  [20, 48, 16, 25, 31], [42, 50, 18, 21, 49], [62, 45, 13, 30, 36],
  [20, 20, 16, 16, 19], [43, 21, 19, 16, 28], [62, 21, 12, 16, 21],
  [-57, -48, 19, 23, 19], [-37, -49, 15, 25, 29], [-18, -47, 16, 26, 20],
  [-57, -20, 19, 15, 13],
  [19, -20, 15, 15, 16], [41, -21, 20, 17, 25], [61, -21, 14, 17, 20],
  [19, -49, 15, 24, 24], [42, -47, 18, 22, 18], [62, -48, 13, 22, 14],
] as const;
