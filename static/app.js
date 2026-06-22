const resetBtn = document.getElementById('reset');
const cmdInput = document.getElementById('cmd');
const commandOut = document.getElementById('commandOut');
const stateOut = document.getElementById('stateOut');
const geometryOut = document.getElementById('geometryOut');
const metricsOut = document.getElementById('metricsOut');
const siteOut = document.getElementById('siteOut');
const graphOut = document.getElementById('graphOut');
const debugOut = document.getElementById('debugOut');
const scoreOut = document.getElementById('score');
const modelView = document.getElementById('modelView');
const examplesEl = document.getElementById('examples');

const examples = [
  '\u5411\u5357 \u5efa\u4e00\u4e2a10m\u9ad8\u7684cutain \u4e24\u5c42\u9ad8\u7684\u4f4f\u5b85',
  'build a 10m high curtain wall two floor residential building facing south',
  'move 10m left',
  'rotate 30 degrees',
  'make it taller'
];

function format(value) {
  return JSON.stringify(value, null, 2);
}

function inferTrace(data) {
  if (Array.isArray(data.graph_trace) && data.graph_trace.length) return data.graph_trace;
  if (Array.isArray(data.trace) && data.trace.length) return data.trace;
  if (data.route) return [data.route];

  const action = data.command && data.command.action;
  if (action === 'move' || action === 'rotate') return ['Reason', 'Position', 'Score'];
  if (action === 'scale' || action === 'height_change' || action === 'bay_change' || action === 'create_building') {
    return ['Reason', 'Get Site Information', 'Generate Building Form', 'Score'];
  }
  if (data.question || (Array.isArray(data.errors) && data.errors.length)) return ['Reason', 'Ask User Question'];
  if (data.state && data.geometry_payload) return ['Reset'];
  return ['Waiting For Command'];
}

function setOutput(data) {
  commandOut.textContent = format(data.command || {});
  stateOut.textContent = format(data.state || {});
  geometryOut.textContent = format(data.geometry_payload || {});
  metricsOut.textContent = format(data.metrics || {});
  siteOut.textContent = format(data.site_info || {});
  graphOut.textContent = format(inferTrace(data));
  scoreOut.textContent = data.score ?? 100;
  drawModel(data.state || {}, data.metrics || {}, data.site_info || {});
}

function isoPoint(x, y, z) {
  return {
    x: 180 + (x - y) * 0.78,
    y: 270 + (x + y) * 0.36 - z
  };
}

function pointsToString(points) {
  return points.map((point) => `${point.x.toFixed(1)},${point.y.toFixed(1)}`).join(' ');
}

function svgEl(name, attrs = {}) {
  const element = document.createElementNS('http://www.w3.org/2000/svg', name);
  Object.entries(attrs).forEach(([key, value]) => element.setAttribute(key, value));
  return element;
}

function addPolygon(parent, points, className) {
  parent.appendChild(svgEl('polygon', {
    points: pointsToString(points),
    class: className
  }));
}

function addLine(parent, a, b, className) {
  parent.appendChild(svgEl('line', {
    x1: a.x.toFixed(1),
    y1: a.y.toFixed(1),
    x2: b.x.toFixed(1),
    y2: b.y.toFixed(1),
    class: className
  }));
}

function rotatePoint(x, y, orientation) {
  if (orientation === 'east') return { x: y, y: -x };
  if (orientation === 'west') return { x: -y, y: x };
  if (orientation === 'north') return { x: -x, y: -y };
  return { x, y };
}

function makeCorner(x, y, z, orientation, offsetX, offsetY) {
  const rotated = rotatePoint(x, y, orientation);
  return isoPoint(rotated.x + offsetX, rotated.y + offsetY, z);
}

function drawModel(state, metrics, siteInfo) {
  const position = state.position || { x: 0, y: 0, z: 0 };
  const scale = Number(state.scale || 1);
  const height = Number(state.height || 3);
  const floors = Math.max(1, Number(state.floors || 1));
  const bays = Math.max(1, Number(state.bays || floors || 1));
  const orientation = state.orientation || 'south';
  const footprintArea = Number(metrics.footprint_area || state.footprint_area || 120) * scale;
  const siteArea = Number(siteInfo.site_area || metrics.site_area || state.site_area || 1200);

  const footprintWidthM = Math.sqrt(footprintArea * 1.45);
  const footprintDepthM = footprintArea / Math.max(1, footprintWidthM);
  const metreScale = Math.min(5.8, Math.max(2.8, 130 / Math.max(footprintWidthM, footprintDepthM, 20)));
  const width = footprintWidthM * metreScale;
  const depth = footprintDepthM * metreScale;
  const modelHeight = Math.max(28, height * 9);
  const offsetX = Math.max(-40, Math.min(40, position.x * 3));
  const offsetY = Math.max(-40, Math.min(40, position.y * 3));

  modelView.replaceChildren();

  const siteSize = Math.min(230, Math.max(150, Math.sqrt(siteArea) * 4));
  const siteHalf = siteSize / 2;
  addPolygon(modelView, [
    isoPoint(-siteHalf, -siteHalf, 0),
    isoPoint(siteHalf, -siteHalf, 0),
    isoPoint(siteHalf, siteHalf, 0),
    isoPoint(-siteHalf, siteHalf, 0)
  ], 'site-face');

  const halfW = width / 2;
  const halfD = depth / 2;
  const base = [
    makeCorner(-halfW, -halfD, 0, orientation, offsetX, offsetY),
    makeCorner(halfW, -halfD, 0, orientation, offsetX, offsetY),
    makeCorner(halfW, halfD, 0, orientation, offsetX, offsetY),
    makeCorner(-halfW, halfD, 0, orientation, offsetX, offsetY)
  ];
  const top = [
    makeCorner(-halfW, -halfD, modelHeight, orientation, offsetX, offsetY),
    makeCorner(halfW, -halfD, modelHeight, orientation, offsetX, offsetY),
    makeCorner(halfW, halfD, modelHeight, orientation, offsetX, offsetY),
    makeCorner(-halfW, halfD, modelHeight, orientation, offsetX, offsetY)
  ];

  addPolygon(modelView, [base[1], base[2], top[2], top[1]], 'building-side');
  addPolygon(modelView, [base[2], base[3], top[3], top[2]], 'building-front');
  addPolygon(modelView, top, 'building-top');

  for (let floor = 1; floor < floors; floor += 1) {
    const z = (modelHeight / floors) * floor;
    addLine(
      modelView,
      makeCorner(halfW, -halfD, z, orientation, offsetX, offsetY),
      makeCorner(halfW, halfD, z, orientation, offsetX, offsetY),
      'floor-line'
    );
    addLine(
      modelView,
      makeCorner(halfW, halfD, z, orientation, offsetX, offsetY),
      makeCorner(-halfW, halfD, z, orientation, offsetX, offsetY),
      'floor-line'
    );
  }

  const mullions = state.facade_system === 'curtain_wall' ? Math.max(4, bays * 2) : bays;
  for (let bay = 1; bay < mullions; bay += 1) {
    const x = halfW - width * (bay / mullions);
    addLine(
      modelView,
      makeCorner(x, halfD, 0, orientation, offsetX, offsetY),
      makeCorner(x, halfD, modelHeight, orientation, offsetX, offsetY),
      'mullion-line'
    );
  }

  const north = svgEl('text', { x: '300', y: '36', class: 'north-arrow' });
  north.textContent = 'N';
  modelView.appendChild(north);
  addLine(modelView, { x: 305, y: 62 }, { x: 305, y: 42 }, 'floor-line');

  const label = svgEl('text', { x: '18', y: '354', class: 'model-label' });
  label.textContent = `${floors} floors / ${height.toFixed(1)}m / ${orientation} / ${(metrics.gfa || 0).toFixed(0)} sqm GFA`;
  modelView.appendChild(label);
}

async function postJson(url, body) {
  const res = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body)
  });
  const data = await res.json();
  if (!res.ok) {
    if (data.graph_trace || data.trace || data.route) setOutput(data);
    throw new Error(data.question || data.error || 'Request failed');
  }
  return data;
}

async function getJson(url) {
  const res = await fetch(url, { cache: 'no-store' });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || 'Request failed');
  return data;
}

async function runCommand() {
  const text = cmdInput.value.trim();
  if (!text) return;

  commandOut.textContent = 'Parsing...';
  try {
    setOutput(await postJson('/api/command', { text }));
  } catch (e) {
    commandOut.textContent = `Error: ${e.message}`;
  }
}

async function resetState() {
  const data = await postJson('/api/reset', {});
  setOutput({ command: {}, score: 100, ...data });
}

async function loadDebug() {
  try {
    const data = await getJson('/api/debug');
    debugOut.textContent = format(data);
    graphOut.textContent = format(data.sample_command_trace || data.graph_trace || []);
  } catch (e) {
    debugOut.textContent = `Error: ${e.message}`;
  }
}

examples.forEach((example) => {
  const button = document.createElement('button');
  button.type = 'button';
  button.textContent = example;
  button.addEventListener('click', () => {
    cmdInput.value = example;
    runCommand();
  });
  examplesEl.appendChild(button);
});

resetBtn.addEventListener('click', resetState);
cmdInput.addEventListener('keydown', (event) => {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault();
    runCommand();
  }
});

loadDebug().then(resetState);
