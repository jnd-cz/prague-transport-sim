// SPDX-License-Identifier: AGPL-3.0-or-later
// The timetable's modern trams as numbers (#1520): the 15T, the KT8D5R.N2P, the 14T and the 52T as src/tramTypes.js builds
// their light exterior models, and their running gear as src/articulated.js places it. Every figure's source is in
// docs/research/tram-models.md; [M] there marks what was measured on a drawing or judged by a photo.
//
// Lengths along the vehicle (`d`) in m from its front end (the KT8D5R.N2P's: its front coupler's face), heights over the
// rail top, x to the vehicle's left. The right side is the doors' side. A paint is a key of COLOURS.
//   body      { width, height (of the roof's top), bottom, roof: [[height, m in from the side], ...] over the eaves }
//   shells    the sections' bodies from-to; between two the bellows (`bellows` { bottom, top, in, c: two paints })
//   bands     the paint by height, the whole length; blocks: { d, y, c, side } painted over them, in order
//   windows   { d, y, side ('R', 'L', none: both), c }
//   doors     { d, y, kind: 'slide' (two leaves outside the body) | 'fold' (four leaves folding in) | 'shut', side }
//   wells     the skirt cut away over the bogies: [d0, d1, top]
//   ends      { f, r }: `from` where the end leaves the straight side; `nose` [[height, d of the face], ...]; `plan`
//             [[share of the half width, share of the way from `from` to the face], ...] from the side to the middle;
//             `paint` { k: [the plan's columns], y, c, side }; `lamps` { x, y, r | w, h, on }; `board` the end panel
//   bogie     { wheel, cover: { half, y, c } }; pantograph: { base: [d, height], head: d, arms: [lower, upper], knee: 1 to
//             the front, -1 to the rear }
export const COLOURS = {
  black: '#17191c', bellows: '#2b2d30', pleat: '#1b1c1e', foldGrey: '#74777a', pleatGrey: '#4b4e50', under: '#26282a', steel: '#5b5e60', gap: '#0d0e0f',
  glass: '#2a333a', sky: '#6d7f8a', cab: '#27313a', saloon: '#d8d3c4', step: '#77797a',
  red15: '#c3161c', white15: '#e6e8e9', silver: '#aeb3b6',
  redKT: '#c2151b', whiteKT: '#efeee8', greyKT: '#4e5254', doorKT: '#8a8c8b',
  redPID: '#dc2a1d', greyPID: '#c6c9c3', blackPID: '#1e2023',
  arm: '#e5a313', head: '#33363a', lamp: '#e9ecec', red: '#a3161a', amber: '#d9790f', board: '#0a0b0b', digit: '#ffb526',
};

const free = (at, centre, wheelbase = 1.9) => ({ at, centre, turn: 'free', wheelbase });
const fixed = (at, wheelbase) => ({ at, turn: 'fixed', wheelbase });
const limited = (at, wheelbase) => ({ at, turn: 'limited', maxAngle: 0.087, wheelbase });
const sec = (from, to, ...bogies) => ({ from, to, bogies });
const pin = (at, bogie) => ({ at, yaw: 0.6, pitch: null, ...(bogie ? { bogie: { turn: 'free', wheelbase: 1.9 } } : {}) });
const both = (...L) => L;

// --- Škoda 15T ForCity Alfa
// Exterior signs (#1572). d in metres from the leading end, adjusted to the
// clear glazing of these models. The opposite side's position and role are
// independent of those on the door side. KT8 is turned end for end on reversal.
const display = (d, y, w = 1.20, side = 'R') => ({ d, y, w, side });
const repeater = (d, y) => ({ d, y, w: 0.36, side: 'L', number: true });
const T15 = {
  id: '15T', name: 'Škoda 15T ForCity Alfa', length: 31.4,
  gear: { sections: [sec(0, 10.90, free(2.16, 1.85)), sec(10.90, 20.51), sec(20.51, 31.40, free(29.22, 29.57))],
    joints: [10.90, 20.51].map((at) => ({ at, yaw: 0.6, pitch: null, bogie: { turn: 'free', wheelbase: 1.9, pivots: 'axles' } })) },
  body: { width: 2.46, height: 3.45, bottom: 0.33, roof: [[2.93, 0], [3.0, 0.02], [3.25, 0.12], [3.38, 0.27], [3.45, 0.5]] },
  shells: [[0, 10.42], [11.38, 20.03], [20.99, 31.4]],
  bellows: { bottom: 0.66, top: 3.33, in: 0.05 },
  bands: [[0.33, 0.80, 'red15'], [0.80, 1.15, 'white15'], [1.15, 2.93, 'black'], [2.93, 3.0, 'silver'], [3.0, 3.45, 'black']],
  blocks: [],
  windows: [
    { d: [1.45, 2.10], y: [1.20, 2.55], c: 'cab' },
    { d: [2.95, 3.40], y: [1.20, 2.45] }, { d: [5.35, 6.90], y: [1.20, 2.12] }, { d: [8.85, 9.65], y: [1.20, 2.45] },
    { d: [12.15, 12.98], y: [1.20, 2.45] }, { d: [14.92, 16.48], y: [1.20, 2.12] }, { d: [18.42, 19.22], y: [1.20, 2.45] },
    { d: [21.75, 22.55], y: [1.20, 2.45] }, { d: [24.48, 26.0], y: [1.20, 2.12] }, { d: [28.0, 28.78], y: [1.20, 2.45] },
    { d: [29.5, 30.05], y: [1.20, 2.55] },
    // (the left side has windows where the right one has doors)
    ...[4.45, 7.77, 14.02, 17.32, 23.62, 26.90].map((m) => ({ d: [m - 0.62, m + 0.62], y: [1.20, 2.45], side: 'L' })),
  ],
  doors: [4.45, 7.77, 14.02, 17.32, 23.62, 26.90].map((m) => ({ d: [m - 0.68, m + 0.68], y: [0.38, 2.60], kind: 'slide', side: 'R', c: 'black', low: 'red15', lowY: 0.80, edge: 'red15' })),
  wells: [[0.55, 3.30, 0.78], [9.60, 10.42, 0.78], [11.38, 12.25, 0.78], [19.20, 20.03, 0.78], [20.99, 21.85, 0.78], [28.12, 30.85, 0.78]],
  ends: { f: {
    from: 1.40, nose: [[0.33, 0.16], [0.55, 0.03], [0.80, 0], [0.98, 0.05], [1.15, 0.17], [1.40, 0.27], [2.0, 0.44], [2.5, 0.62], [2.93, 0.82], [3.0, 0.86], [3.25, 1.02], [3.38, 1.16], [3.45, 1.36]],
    far: [0, 2, 4, 8, 10, 12], plan: [[1, 0], [1, 0.30], [0.985, 0.62], [0.93, 0.83], [0.80, 0.94], [0.45, 0.99], [0, 1]], farPlan: [0, 2, 4, 6],
    paint: [{ k: [0, 2], y: [0.33, 0.78], c: 'gap' }, { k: [1, 2], y: [1.40, 2.55], c: 'cab' }, { k: [3, 6], y: [1.40, 3.0], c: 'cab' }, { k: [2, 3], y: [1.15, 3.25], c: 'red15' }, { k: [2, 6], y: [3.0, 3.38], c: 'red15' }, { k: [3, 6], y: [2.93, 3.0], c: 'cab' }],
    lamps: [{ x: 0.86, y: 0.98, w: 0.30, h: 0.11, on: 'head' }, { x: 1.03, y: 1.0, w: 0.10, h: 0.10, on: 'ind' }, { x: 0.80, y: 0.62, w: 0.14, h: 0.06, on: 'pos' }],
    board: { x: 0, y: 2.80, w: 1.48, h: 0.235 },
  }, r: {
    paint: [{ k: [0, 2], y: [0.33, 0.78], c: 'gap' }, { k: [1, 2], y: [1.40, 2.55], c: 'glass' }, { k: [3, 6], y: [1.40, 3.0], c: 'glass' }, { k: [3, 6], y: [2.93, 3.0], c: 'glass' }],
    lamps: [{ x: 0.90, y: 1.02, w: 0.16, h: 0.11, on: 'tail' }, { x: 0.72, y: 1.0, w: 0.14, h: 0.10, on: 'brake' }, { x: 1.04, y: 1.0, w: 0.09, h: 0.10, on: 'ind' }, { x: 0.80, y: 0.62, w: 0.14, h: 0.06, on: 'tail' }],
  } },
  sideBoards: [display(6.12, 2.30), display(15.70, 2.30), display(25.24, 2.30), repeater(9.20, 2.28)],
  boxes: [{ d: [0.80, 0.98], x: [1.30, 1.44], y: [1.95, 2.45], c: 'black' }, { d: [0.80, 0.98], x: [-1.44, -1.30], y: [1.95, 2.45], c: 'black' }],
  bogie: { wheel: 0.333, cover: { half: 1.28, y: [0.27, 0.72], c: 'red15', rim: 'gap' } },
  pantograph: { base: [2.95, 3.50], head: 2.30, arms: [1.55, 1.75], knee: -1 },
};

// --- ČKD Tatra KT8D5R.N2P, the red and white livery
const KT_END = {
  from: 1.78, nose: [[0.36, 0.72], [0.55, 0.60], [0.72, 0.53], [1.05, 0.52], [1.45, 0.53], [1.55, 0.55], [2.05, 0.60], [2.55, 0.66], [2.87, 0.71], [2.95, 0.74], [3.05, 0.88], [3.12, 1.12]],
  far: [0, 2, 5, 8, 10, 11], plan: [[1, 0], [0.955, 0.42], [0.86, 0.86], [0.78, 0.965], [0.40, 0.99], [0, 1]], farPlan: [0, 2, 3, 5],
};
const KT8 = {
  id: 'KT8', name: 'ČKD Tatra KT8D5R.N2P', length: 31.34,
  gear: { sections: [sec(0.52, 11.92, free(4.42)), sec(11.92, 19.42), sec(19.42, 30.82, free(26.92))], joints: [pin(11.92, true), pin(19.42, true)] },
  body: { width: 2.48, height: 3.12, bottom: 0.36, roof: [[2.87, 0], [2.95, 0.03], [3.05, 0.14], [3.12, 0.42]] },
  shells: [[0.52, 11.42], [12.42, 18.92], [19.92, 30.82]],
  bellows: { bottom: 0.50, top: 3.05, in: 0.03 },
  bands: [[0.36, 0.72, 'whiteKT'], [0.72, 1.45, 'redKT'], [1.45, 1.55, 'whiteKT'], [1.55, 2.87, 'greyKT'], [2.87, 3.12, 'whiteKT']],
  // the low middle section: the red drops from 1.45 to 1.0 m between its slopes (`slopes`)
  blocks: [{ d: [13.95, 17.39], y: [0.92, 1.02], c: 'whiteKT' }, { d: [13.95, 17.39], y: [1.02, 1.55], c: 'greyKT' }],
  slopes: [{ d: [13.05, 13.95], y: [0.72, 1.62], low: [1.45, 0.92], line: 0.10, under: 'redKT', c: 'whiteKT', over: 'greyKT' },
    { d: [17.39, 18.29], y: [0.72, 1.62], low: [0.92, 1.45], line: 0.10, under: 'redKT', c: 'whiteKT', over: 'greyKT' }],
  windows: [
    { d: [3.58, 5.20], y: [1.74, 2.80] }, { d: [5.48, 7.08], y: [1.74, 2.80] }, { d: [9.32, 10.92], y: [1.74, 2.80] },
    { d: [13.30, 14.72], y: [1.62, 2.80] }, { d: [13.95, 14.72], y: [1.20, 1.62] }, { d: [16.62, 18.04], y: [1.62, 2.80] }, { d: [16.62, 17.39], y: [1.20, 1.62] },
    { d: [20.42, 22.02], y: [1.74, 2.80] }, { d: [24.26, 25.86], y: [1.74, 2.80] }, { d: [26.14, 27.76], y: [1.74, 2.80] },
  ],
  doors: [[1.86, 2.86], [7.50, 8.86], [14.98, 16.36], [22.48, 23.84], [28.48, 29.48]].flatMap((d) => [{ d, y: [0.42, 2.50], kind: 'fold', side: 'R', c: 'doorKT' }, { d, y: [0.42, 2.50], kind: 'shut', side: 'L', c: 'doorKT' }]),
  wells: [],
  ends: { f: { ...KT_END,
    paint: [{ k: [0, 2], y: [1.55, 2.87], c: 'cab' }, { k: [2, 5], y: [1.55, 2.87], c: 'cab' }, { k: [2, 3], y: [1.55, 2.87], c: 'greyKT' }],
    lamps: [{ x: 0.74, y: 1.10, r: 0.115, on: 'head' }, { x: 0.50, y: 1.06, r: 0.065, on: 'pos' }, { x: 1.10, y: 1.28, w: 0.09, h: 0.13, on: 'ind' }, { x: 1.10, y: 1.0, w: 0.09, h: 0.11, on: 'tail0' }],
    board: { x: 0, y: 2.66, w: 1.24, h: 0.23 },
  }, r: { ...KT_END,
    paint: [{ k: [0, 2], y: [1.55, 2.87], c: 'cab' }, { k: [2, 5], y: [1.55, 2.87], c: 'cab' }, { k: [2, 3], y: [1.55, 2.87], c: 'greyKT' }],
    lamps: [{ x: 0.74, y: 1.10, r: 0.115, on: 'off' }, { x: 0.50, y: 1.06, r: 0.065, on: 'brake' }, { x: 1.10, y: 1.28, w: 0.09, h: 0.13, on: 'ind' }, { x: 1.10, y: 1.0, w: 0.09, h: 0.11, on: 'tail' }],
  } },
  sideBoards: [display(6.28, 2.60), display(17.33, 2.60),
    display(14.01, 2.60, 1.20, 'L'), display(25.06, 2.60, 1.20, 'L')],
  boxes: [
    ...both([0.40, 0.72], [30.62, 30.94]).flatMap((d) => [{ d, x: [-0.98, -0.12], y: [0.72, 0.86], c: 'silver' }, { d, x: [0.12, 0.98], y: [0.72, 0.86], c: 'silver' }]),
    { d: [0, 1.0], x: [-0.09, 0.09], y: [0.50, 0.68], c: 'gap' }, { d: [30.34, 31.34], x: [-0.09, 0.09], y: [0.50, 0.68], c: 'gap' },
    { d: [0.62, 0.76], x: [-1.30, -1.12], y: [2.25, 2.70], c: 'gap' },
    // (the roof's boxes and the rear collector, folded)
    { d: [2.2, 3.5], x: [-0.6, 0.6], y: [3.10, 3.27], c: 'silver' }, { d: [8.0, 10.2], x: [-0.7, 0.7], y: [3.10, 3.30], c: 'silver' }, { d: [14.6, 16.7], x: [-0.75, 0.75], y: [3.10, 3.40], c: 'silver' },
    { d: [21.0, 23.4], x: [-0.7, 0.7], y: [3.10, 3.30], c: 'silver' }, { d: [27.9, 29.2], x: [-0.6, 0.6], y: [3.10, 3.27], c: 'silver' },
    { d: [25.2, 27.0], x: [-0.35, 0.35], y: [3.32, 3.40], c: 'arm' }, { d: [26.7, 26.95], x: [-0.80, 0.80], y: [3.44, 3.50], c: 'head' },
  ],
  bogie: { wheel: 0.35, cover: null },
  pantograph: { base: [5.0, 3.30], head: 4.45, arms: [1.45, 1.75], knee: -1 },
};

// --- Škoda 14T Elektra, in PID's livery
const S14 = [[4.525, 1.88], [15.125, 1.88], [25.725, 1.88]].map((a) => fixed(...a));
const T14 = {
  id: '14T', name: 'Škoda 14T Elektra', length: 30.25,
  gear: { sections: [sec(0, 6.65, S14[0]), sec(6.65, 12.98), sec(12.98, 17.27, S14[1]), sec(17.27, 23.60), sec(23.60, 30.25, S14[2])], joints: [6.65, 12.98, 17.27, 23.60].map((at) => pin(at)) },
  body: { width: 2.46, height: 3.20, bottom: 0.28, roof: [[2.50, 0], [2.62, 0.02], [2.90, 0.12], [3.10, 0.28], [3.20, 0.52]] },
  shells: [[0, 6.27], [7.03, 12.60], [13.36, 16.89], [17.65, 23.22], [23.98, 30.25]],
  bellows: { bottom: 0.28, top: 3.14, in: 0.04, c: ['foldGrey', 'pleatGrey'] },
  bands: [[0.28, 1.20, 'greyPID'], [1.20, 2.50, 'blackPID'], [2.50, 3.20, 'greyPID']],
  blocks: [
    ...[[1.90, 4.50], [8.55, 11.08], [19.17, 21.70], [25.75, 28.35]].map((d) => ({ d, y: [2.50, 3.20], c: 'redPID' })),
    ...[[1.90, 4.50], [25.75, 28.35]].map((d) => ({ d, y: [0.28, 1.20], c: 'redPID' })),
    ...[[8.55, 11.08], [19.17, 21.70]].map((d) => ({ d, y: [0.28, 1.20], c: 'redPID', side: 'L' })),
    ...[[8.88, 10.72], [19.53, 21.37]].map((d) => ({ d, y: [0.28, 1.20], c: 'redPID', side: 'R' })),
    ...[[7.35, 8.88], [10.72, 12.25], [18.0, 19.53], [21.37, 22.90]].map((d) => ({ d, y: [0.28, 1.20], c: 'blackPID', side: 'R' })),
  ],
  windows: [
    { d: [3.12, 4.45], y: [1.50, 2.42] }, { d: [4.62, 5.95], y: [1.50, 2.42] }, { d: [24.30, 25.63], y: [1.50, 2.42] }, { d: [25.80, 27.13], y: [1.50, 2.42] },
    { d: [13.72, 15.05], y: [1.50, 2.42] }, { d: [15.20, 16.53], y: [1.50, 2.42] },
    { d: [9.03, 10.57], y: [1.25, 2.42] }, { d: [19.68, 21.22], y: [1.25, 2.42] },
    { d: [2.08, 2.92], y: [1.50, 2.42], side: 'L', c: 'cab' },
    ...[[7.45, 8.78], [10.82, 12.15], [18.10, 19.43], [21.47, 22.80]].map((d) => ({ d, y: [1.25, 2.42], side: 'L' })),
  ],
  doors: [
    ...[[7.48, 8.82], [10.78, 12.12], [18.13, 19.47], [21.43, 22.77]].map((d) => ({ d, y: [0.32, 2.42], kind: 'slide', side: 'R', c: 'blackPID' })),
    { d: [2.08, 2.88], y: [0.32, 2.42], kind: 'shut', leaves: 1, side: 'R', c: 'blackPID', low: 'redPID', lowY: 0.72 },
    { d: [27.37, 28.17], y: [0.32, 2.42], kind: 'slide', leaves: 1, side: 'R', c: 'blackPID' },
  ],
  wells: [],
  ends: { f: {
    from: 1.90, nose: [[0.28, 0.22], [0.50, 0.05], [0.90, 0], [1.35, 0.10], [1.60, 0.21], [2.0, 0.40], [2.50, 0.64], [2.65, 0.72], [2.90, 0.86], [3.10, 1.02], [3.20, 1.26]],
    far: [0, 2, 3, 6, 8, 10], plan: [[1, 0], [0.985, 0.34], [0.90, 0.74], [0.80, 0.90], [0.42, 0.985], [0, 1]], farPlan: [0, 2, 3, 5],
    paint: [{ k: [0, 6], y: [0.28, 3.20], c: 'greyPID' }, { k: [0, 2], y: [1.60, 2.65], c: 'cab' }, { k: [3, 6], y: [1.35, 2.90], c: 'cab' }, { k: [3, 6], y: [0.28, 1.35], c: 'redPID', side: 'L' }],
    lamps: [{ x: 0.93, y: 1.02, r: 0.075, on: 'ind' }, { x: 0.94, y: 0.86, r: 0.08, on: 'head' }, { x: 0.93, y: 0.70, r: 0.065, on: 'pos' }, { x: 0.86, y: 0.45, w: 0.14, h: 0.05, on: 'pos' }],
    board: { x: 0, y: 2.62, w: 1.24, h: 0.23 },
  }, r: {
    lamps: [{ x: 0.93, y: 1.05, r: 0.09, on: 'tail' }, { x: 0.94, y: 0.87, r: 0.07, on: 'brake' }, { x: 0.93, y: 0.71, r: 0.07, on: 'ind' }, { x: 0.86, y: 0.45, w: 0.16, h: 0.05, on: 'tail' }],
  } },
  sideBoards: [display(5.28, 2.25), display(15.86, 2.25), display(24.97, 2.25), repeater(8.10, 2.25)],
  boxes: [
    { d: [0.50, 0.62], x: [1.22, 1.42], y: [1.95, 2.45], c: 'black' }, { d: [0.55, 1.25], x: [1.24, 1.30], y: [2.86, 2.94], c: 'black' },
    { d: [0.95, 1.10], x: [-1.40, -1.24], y: [1.75, 2.15], c: 'black' },
    ...[[1.6, 2.9], [7.6, 9.4], [10.2, 12.0], [13.7, 16.5], [18.2, 20.0], [20.8, 22.6], [25.0, 27.2]].map((d) => ({ d, x: [-0.72, 0.72], y: [3.18, 3.37], c: 'step' })),
  ],
  bogie: { wheel: 0.305, cover: null },
  pantograph: { base: [4.05, 3.42], head: 4.55, arms: [1.45, 1.75], knee: 1 },
};

// --- Škoda 52T ForCity Plus, PID's livery
const T52 = {
  id: '52T', name: 'Škoda 52T ForCity Plus', length: 31.99,
  gear: { sections: [sec(0, 9.38, free(2.25, undefined, 1.8)), sec(9.38, 13.72, limited(11.56, 1.8)), sec(13.72, 18.27), sec(18.27, 22.61, limited(20.43, 1.8)), sec(22.61, 31.99, free(29.74, undefined, 1.8))],
    joints: [9.38, 13.72, 18.27, 22.61].map((at) => pin(at)) },
  body: { width: 2.50, height: 3.45, bottom: 0.24, roof: [[3.0, 0], [3.08, 0.02], [3.28, 0.12], [3.40, 0.27], [3.45, 0.48]] },
  shells: [[0, 9.05], [9.71, 13.39], [14.05, 17.94], [18.60, 22.28], [22.94, 31.99]],
  bellows: { bottom: 0.30, top: 3.40, in: 0.04 },
  bands: [[0.24, 1.20, 'greyPID'], [1.20, 3.0, 'blackPID'], [3.0, 3.45, 'greyPID']],
  blocks: [
    ...[[4.15, 9.05], [14.05, 17.94], [22.94, 27.84]].flatMap((d) => [{ d, y: [3.0, 3.45], c: 'redPID' }, { d, y: [0.24, 1.20], c: 'redPID' }]),
    ...[[4.15, 5.72], [7.12, 8.66], [14.46, 15.98], [23.33, 24.87], [26.27, 27.84]].map((d) => ({ d, y: [0.24, 1.20], c: 'blackPID', side: 'R' })),
  ],
  windows: [
    { d: [1.62, 2.04], y: [1.45, 2.55], c: 'cab' }, { d: [2.68, 3.86], y: [1.30, 2.45] }, { d: [5.98, 6.92], y: [1.30, 2.45] },
    { d: [10.16, 11.40], y: [1.30, 2.45] }, { d: [11.74, 12.98], y: [1.30, 2.45] }, { d: [16.25, 17.45], y: [1.30, 2.45] },
    { d: [19.02, 20.26], y: [1.30, 2.45] }, { d: [20.60, 21.84], y: [1.30, 2.45] },
    { d: [25.07, 26.01], y: [1.30, 2.45] }, { d: [28.13, 29.31], y: [1.30, 2.45] }, { d: [29.86, 30.50], y: [1.45, 2.45] },
    ...[[4.35, 5.55], [7.30, 8.50], [14.55, 15.80], [23.50, 24.70], [26.45, 27.65]].map((d) => ({ d, y: [1.30, 2.45], side: 'L' })),
  ],
  doors: [[4.27, 5.60], [7.24, 8.57], [14.56, 15.89], [23.42, 24.75], [26.39, 27.72]].map((d) => ({ d, y: [0.30, 2.50], kind: 'slide', side: 'R', c: 'blackPID' })),
  wells: [[1.15, 3.42, 0.72], [10.40, 12.72, 0.72], [19.27, 21.59, 0.72], [28.57, 30.84, 0.72]],
  ends: { f: {
    from: 1.50, nose: [[0.24, 0.20], [0.50, 0.04], [0.75, 0], [0.96, 0.03], [1.30, 0.17], [1.60, 0.30], [2.0, 0.44], [2.5, 0.60], [3.0, 0.78], [3.08, 0.81], [3.28, 0.92], [3.40, 1.08], [3.45, 1.34]],
    far: [0, 2, 3, 4, 8, 10, 12], plan: [[1, 0], [1, 0.30], [0.975, 0.62], [0.90, 0.82], [0.78, 0.93], [0.28, 0.995], [0, 1]], farPlan: [0, 2, 3, 5, 6],
    paint: [{ k: [0, 1], y: [0.24, 0.72], c: 'gap' }, { k: [1, 2], y: [1.30, 2.5], c: 'cab' }, { k: [2, 3], y: [0.96, 3.08], c: 'greyPID' }, { k: [3, 6], y: [0.96, 3.45], c: 'black' }, { k: [3, 6], y: [1.30, 2.5], c: 'cab' }, { k: [3, 6], y: [2.5, 3.0], c: 'cab' }, { k: [5, 6], y: [0.24, 0.96], c: 'redPID' }],
    lamps: [{ x: 0.84, y: 1.10, w: 0.26, h: 0.11, on: 'head' }, { x: 1.04, y: 1.10, w: 0.09, h: 0.11, on: 'ind' }, { x: 0.63, y: 1.10, w: 0.10, h: 0.07, on: 'pos' }],
    board: { x: 0, y: 2.72, w: 1.48, h: 0.235 },
  }, r: {
    lamps: [{ x: 0.90, y: 1.10, w: 0.18, h: 0.11, on: 'tail' }, { x: 0.70, y: 1.10, w: 0.14, h: 0.09, on: 'brake' }, { x: 1.04, y: 1.10, w: 0.09, h: 0.11, on: 'ind' }],
  } },
  sideBoards: [{ ...display(3.27, 2.30, 1.13), short: true }, display(12.36, 2.30), display(21.22, 2.30), { ...display(28.72, 2.30, 1.13), short: true }, repeater(5.1, 2.30)],
  boxes: [{ d: [0.86, 1.02], x: [1.30, 1.46], y: [1.95, 2.45], c: 'black' }, { d: [0.86, 1.02], x: [-1.46, -1.30], y: [1.95, 2.45], c: 'black' },
    ...[[4.4, 8.6], [14.4, 17.6], [23.4, 27.6]].map((d) => ({ d, x: [-0.70, 0.70], y: [3.42, 3.52], c: 'step' }))],
  bogie: { wheel: 0.32, cover: { half: 1.08, y: [0.20, 0.64], c: 'greyPID', rim: 'gap' } },
  pantograph: { base: [2.45, 3.50], head: 2.15, arms: [1.55, 1.70], knee: -1 },
};

for (const T of [T15, KT8, T14, T52]) {
  // (the rear end: its own paint and lamps over the front's shape, and its number)
  T.ends.r = { board: T === KT8 ? { ...T.ends.f.board } : { x: 0, y: T.ends.f.board.y, w: 0.365, h: 0.23 }, ...Object.fromEntries(['from', 'nose', 'far', 'plan', 'farPlan', 'paint'].map((k) => [k, T.ends.f[k]])), ...T.ends.r };
}
export const SHAPES = { '15T': T15, KT8, '14T': T14, '52T': T52 };
