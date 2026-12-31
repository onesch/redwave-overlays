const test = require('node:test');
const assert = require('node:assert/strict');

const { FakeDocument } = require('../helpers/dom');
const { BASE_UPDATER } = require('../helpers/modules');

const TRACK_MAP_UPDATER = '../../../frontend/overlays/track-map/track-mapUpdater.js';
const TRACK_MAP_RENDERER = '../../../frontend/overlays/track-map/track-mapRenderer.js';

// Track-map overlay markup: the map container and the track line.
function createTrackMapDocument() {
  const document = new FakeDocument({ 'track-container': '', 'track-line': '' });
  document.getElementById('track-container').rect = { width: 300, height: 100, left: 0, top: 0 };
  return document;
}

test('TrackMapUpdater loads the track type and follows runtime changes', async () => {
  const { BaseUpdater } = await import(BASE_UPDATER);
  const { TrackMapUpdater } = await import(TRACK_MAP_UPDATER);
  const types = [];
  let typeListener;

  const updater = new TrackMapUpdater(
    {},
    { setTrackType: (type) => types.push(type) },
    {
      electronAPI: {
        getTrackType: async () => 'circle',
        onTrackTypeUpdate: (listener) => { typeListener = listener; },
      },
    },
  );

  assert.ok(updater instanceof BaseUpdater);
  assert.equal(updater.overlayName, 'track-map');

  await updater.initFeature();
  typeListener('linear');
  assert.deepEqual(types, ['circle', 'linear']);
});

// The SVG drawn into #track-line by the last layout.
function getTrackSvg(document) {
  return document.getElementById('track-line').children[0];
}

test('TrackMapRenderer draws the synthetic layouts as SVG', async () => {
  const { TrackMapRenderer } = await import(TRACK_MAP_RENDERER);
  const document = createTrackMapDocument();
  const renderer = new TrackMapRenderer(document);
  const trackLine = document.getElementById('track-line');

  renderer.setTrackType('circle');
  assert.equal(document.body.dataset.trackType, 'circle');
  assert.equal(document.getElementById('track-container').style.aspectRatio, '100 / 100');
  assert.ok(trackLine.classList.contains('circle'));

  // Outline, surface and the 2x5 start/finish grid.
  const [outer, surface, startFinish] = getTrackSvg(document).children;
  assert.ok(outer.classList.contains('outer'));
  assert.ok(surface.classList.contains('surface'));
  assert.ok(startFinish.classList.contains('track-start-finish'));
  assert.equal(startFinish.children.length, 10);

  // Switching the type replaces the previous drawing.
  renderer.setTrackType('linear');
  assert.equal(trackLine.children.length, 1);
  assert.ok(trackLine.classList.contains('linear'));
  assert.ok(!trackLine.classList.contains('circle'));
  assert.equal(getTrackSvg(document).getAttribute('viewBox'), '0 0 300 75');
});

test('TrackMapRenderer fits the real track to its points', async () => {
  const { TrackMapRenderer } = await import(TRACK_MAP_RENDERER);
  const document = createTrackMapDocument();
  const renderer = new TrackMapRenderer(document);

  // Nothing to draw until the backend sends the geometry.
  renderer.setTrackType('track');
  assert.equal(document.getElementById('track-line').children.length, 0);

  renderer.render({
    status: 'ok',
    cars: [],
    track: {
      id: 145,
      points: [[10, 20], [110, 20], [110, 70]],
      start_finish: { pct: 0, direction: 1 },
    },
  });

  assert.equal(getTrackSvg(document).getAttribute('viewBox'), '10 20 100 50');
  assert.equal(document.getElementById('track-container').style.aspectRatio, '');
});

test('TrackMapRenderer positions cars and removes them when they leave the track', async () => {
  const { TrackMapRenderer } = await import(TRACK_MAP_RENDERER);
  const document = createTrackMapDocument();
  const renderer = new TrackMapRenderer(document);

  renderer.setTrackType('linear');
  renderer.render({
    status: 'ok',
    player_car_idx: 7,
    cars: [{ car_idx: 7, car_number: '07', class_color: '#f00', lap_dist_pct: 0.5 }],
  });

  // Half a lap is the middle of the line; the 300x75 view box is centered
  // vertically in the 300x100 container.
  const car = renderer.cars[7];
  assert.equal(car.textContent, '07');
  assert.ok(car.classList.contains('player'));
  assert.equal(car.style.transform, 'translate3d(150px, 50px, 0) translate(-50%, -50%)');

  renderer.render({ status: 'ok', player_car_idx: 7, cars: [{ car_idx: 7, lap_dist_pct: -1 }] });
  assert.equal(renderer.cars[7], undefined);
  assert.equal(car.removed, true);
});

test('TrackMapRenderer removes the cars missing from the snapshot', async () => {
  const { TrackMapRenderer } = await import(TRACK_MAP_RENDERER);
  const renderer = new TrackMapRenderer(createTrackMapDocument());
  renderer.setTrackType('linear');
  const player = { car_idx: 0, car_number: '12', lap_dist_pct: 0.3, class_id: 1 };
  const other = { car_idx: 1, car_number: '8', lap_dist_pct: 0.2, class_id: 1 };
  renderer.renderCars([player, other], 0, false);

  renderer.renderCars([player], 0, false);

  assert.deepEqual(Object.keys(renderer.cars), ['0']);
});

test('TrackMapRenderer marks the class leader and moves the mark to the new one', async () => {
  const { TrackMapRenderer } = await import(TRACK_MAP_RENDERER);
  const renderer = new TrackMapRenderer(createTrackMapDocument());
  renderer.setTrackType('linear');
  const first = { car_idx: 0, car_number: '12', lap_dist_pct: 0.3, class_id: 1 };
  const second = { car_idx: 1, car_number: '8', lap_dist_pct: 0.2, class_id: 1 };
  renderer.renderCars(
    [{ ...first, is_class_leader: true }, { ...second, is_class_leader: false }], 5, false
  );
  assert.ok(renderer.cars[0].classList.contains('class-leader'));
  assert.ok(!renderer.cars[1].classList.contains('class-leader'));

  renderer.renderCars(
    [{ ...first, is_class_leader: false }, { ...second, is_class_leader: true }], 5, false
  );

  assert.ok(!renderer.cars[0].classList.contains('class-leader'));
  assert.ok(renderer.cars[1].classList.contains('class-leader'));
});

test('TrackMapRenderer styles cars by class only in multiclass sessions', async () => {
  const { TrackMapRenderer } = await import(TRACK_MAP_RENDERER);
  const document = createTrackMapDocument();
  const renderer = new TrackMapRenderer(document);
  const cars = [
    { car_idx: 1, car_number: '1', class_id: 10, class_color: '#ffda59', lap_dist_pct: 0.1 },
    { car_idx: 2, car_number: '2', class_id: 20, class_color: '#000080', lap_dist_pct: 0.2 },
  ];

  renderer.setTrackType('circle');
  renderer.render({ status: 'ok', multiclass: true, cars });

  const [light, dark] = [renderer.cars[1], renderer.cars[2]];
  assert.equal(light.style['--car-color'], '#ffda59');
  assert.equal(light.dataset.shape, 'circle');
  assert.equal(dark.dataset.shape, 'square');

  // White number on a dark class color, the default dark number otherwise.
  assert.ok(!light.classList.contains('dark-color'));
  assert.ok(dark.classList.contains('dark-color'));

  // A single-class session: the backend sends no class color, so the
  // default color and shape are used.
  renderer.render({
    status: 'ok',
    multiclass: false,
    cars: cars.map((car) => ({ ...car, class_color: null })),
  });
  assert.equal(dark.style['--car-color'], undefined);
  assert.equal(dark.dataset.shape, 'circle');
  assert.ok(!dark.classList.contains('dark-color'));
});
