const test = require('node:test');
const assert = require('node:assert/strict');

const { BASE_UPDATER } = require('../helpers/modules');

const LEADERBOARD_UPDATER = '../../../frontend/overlays/leaderboard/leaderboardUpdater.js';
const LAST_LAP_TIME = '../../../frontend/overlays/leaderboard/lastLapTime.js';
const LEADERBOARD_RENDERER = '../../../frontend/overlays/leaderboard/leaderboardRenderer.js';

test('LeaderboardUpdater loads the Last Lap format and follows runtime changes', async () => {
  const { BaseUpdater } = await import(BASE_UPDATER);
  const { LeaderboardUpdater } = await import(LEADERBOARD_UPDATER);
  const formats = [];
  let formatListener;

  const updater = new LeaderboardUpdater(
    {},
    { setLastLapFormat: (format) => formats.push(format) },
    {
      electronAPI: {
        getLastLapFormat: async () => 'SS.sss',
        onLastLapFormatUpdate: (listener) => { formatListener = listener; },
      },
    },
  );

  assert.ok(updater instanceof BaseUpdater);
  assert.equal(updater.overlayName, 'leaderboard');

  await updater.initFeature();
  formatListener('MM:SS.ss');
  assert.deepEqual(formats, ['SS.sss', 'MM:SS.ss']);
});

test('LastLapTime render in every supported format', async () => {
  const LastLapTime = await import(LAST_LAP_TIME);

  assert.equal(LastLapTime.format(83.456, 'MM:SS.sss'), '01:23.456');
  assert.equal(LastLapTime.format(83.456, 'MM:SS.ss'), '01:23.45');
  assert.equal(LastLapTime.format(83.331, 'SS.sss'), '23.331');
  // Seconds-only formats drop the completed minutes.
  assert.equal(LastLapTime.format(143.009, 'SS.ss'), '23.00');

  // Missing or zero lap times render as the placeholder of the format.
  assert.equal(LastLapTime.format(-1, 'MM:SS.sss'), '--:--.---');
  assert.equal(LastLapTime.format(null, 'SS.ss'), '--.--');
  assert.equal(LastLapTime.format(0, 'SS.sss'), '--.---');
  assert.equal(LastLapTime.placeholder('MM:SS.ss'), '--:--.--');
});

test('LastLapTime formats fall back to the default and every format stays complete', async () => {
  const LastLapTime = await import(LAST_LAP_TIME);

  assert.equal(LastLapTime.normalizeFormat('invalid'), LastLapTime.DEFAULT_FORMAT);
  assert.equal(LastLapTime.format(83.456, 'invalid'), '01:23.456');

  // The renderer reads a header label and column widths per format.
  for (const format of LastLapTime.FORMATS) {
    assert.ok(LastLapTime.headerLabel(format), `no header label for ${format}`);
    assert.deepEqual(
      Object.keys(LastLapTime.columnWidths(format)).sort(),
      ['driver', 'time'],
      `incomplete column widths for ${format}`,
    );
  }
});

test('LastLapTime provides balanced driver and time column widths for every format', async () => {
  const LastLapTime = await import(LAST_LAP_TIME);

  assert.deepEqual(LastLapTime.columnWidths('MM:SS.sss'), { driver: '105px', time: '80px' });
  assert.deepEqual(LastLapTime.columnWidths('MM:SS.ss'), { driver: '115px', time: '70px' });
  assert.deepEqual(LastLapTime.columnWidths('SS.sss'), { driver: '130px', time: '55px' });
  assert.deepEqual(LastLapTime.columnWidths('SS.ss'), { driver: '140px', time: '45px' });

  for (const widths of Object.values(LastLapTime.COLUMN_WIDTHS)) {
    assert.equal(parseInt(widths.driver) + parseInt(widths.time), 185);
  }
});

test('LastLapTime provides a header label appropriate for each format width', async () => {
  const LastLapTime = await import(LAST_LAP_TIME);

  assert.equal(LastLapTime.headerLabel('MM:SS.sss'), 'Last Lap');
  assert.equal(LastLapTime.headerLabel('MM:SS.ss'), 'Last Lap');
  assert.equal(LastLapTime.headerLabel('SS.sss'), 'Last Lp');
  assert.equal(LastLapTime.headerLabel('SS.ss'), 'Last L');
});

test('LeaderboardRenderer places the closest neighbors right next to the player row', async () => {
  const { FakeDocument } = require('../helpers/dom');
  const { LeaderboardRenderer } = await import(LEADERBOARD_RENDERER);

  // Row slots are placed by the CSS grid, not by markup order: ahead-row-1
  // (.s-3) and behind-row-1 (.s1) sit right above and below the player row.
  const rowIds = [1, 2, 3].flatMap((i) => [`ahead-row-${i}`, `behind-row-${i}`]);
  const document = new FakeDocument(Object.fromEntries(rowIds.map((id) => [id, 'row'])));
  const renderer = new LeaderboardRenderer(document);

  const rendered = {};
  renderer.renderCar = (rowId, car) => { rendered[rowId] = car.name; };
  renderer.renderPlayer = () => {};
  renderer.updateSessionLaps = () => {};
  renderer.updateStrengthOfField = () => {};
  renderer.updateSessionTime = () => {};

  const render = (ahead, behind) => {
    Object.keys(rendered).forEach((key) => delete rendered[key]);
    renderer.render({
      player: { laps_started: 0 },
      neighbors: { ahead, behind },
      session_progress: {},
    });
    return { ...rendered };
  };

  // The backend sends both neighbor lists closest first.
  assert.deepEqual(
    render(
      [{ name: 'ahead_1' }, { name: 'ahead_2' }, { name: 'ahead_3' }],
      [{ name: 'behind_1' }, { name: 'behind_2' }, { name: 'behind_3' }],
    ),
    {
      'ahead-row-1': 'ahead_1',
      'ahead-row-2': 'ahead_2',
      'ahead-row-3': 'ahead_3',
      'behind-row-1': 'behind_1',
      'behind-row-2': 'behind_2',
      'behind-row-3': 'behind_3',
    },
  );

  // With a single car ahead it stays right above the player.
  assert.deepEqual(render([{ name: 'ahead_1' }], []), { 'ahead-row-1': 'ahead_1' });
});

test('LeaderboardRenderer shows the pit label of the car as sent by the backend', async () => {
  const { FakeDocument } = require('../helpers/dom');
  const { LeaderboardRenderer } = await import(LEADERBOARD_RENDERER);

  const document = new FakeDocument();
  const renderer = new LeaderboardRenderer(document);

  const name = document.createElement('div');
  const pitFlag = document.createElement('div');
  const row = {
    querySelector: (selector) => ({ '.driver .name': name, '.driver .pit-flag': pitFlag })[selector] ?? null,
  };

  const pitFlagOf = (car) => {
    renderer.renderDriverName(row, car);
    renderer.renderPitFlag(row, car);
    return { text: pitFlag.textContent, display: pitFlag.style.display, inPit: name.classList.contains('in-pit') };
  };

  assert.deepEqual(
    pitFlagOf({ pit_label: 'IN PIT', is_on_pit_road: true }),
    { text: 'IN PIT', display: 'inline-flex', inPit: true },
  );
  assert.deepEqual(
    pitFlagOf({ pit_label: 'L6', is_on_pit_road: false }),
    { text: 'L6', display: 'inline-flex', inPit: false },
  );
  // No pit stop: the flag is hidden.
  assert.equal(pitFlagOf({ pit_label: null, is_on_pit_road: false }).display, 'none');
});

test('LeaderboardRenderer draws the class color gradient only when the backend sends a color', async () => {
  const { FakeDocument } = require('../helpers/dom');
  const { LeaderboardRenderer } = await import(LEADERBOARD_RENDERER);

  const document = new FakeDocument();
  const renderer = new LeaderboardRenderer(document);

  const pos = document.createElement('div');
  const num = document.createElement('div');
  const row = { querySelector: (selector) => ({ '.pos': pos, '.num': num })[selector] ?? null };

  renderer.renderPositionAndCar(row, { place: 1, car_number: '12', class_color: '#ff0000' });
  assert.match(num.style.backgroundImage, /rgba\(255,0,0,1\)/);

  // Single-class session or a class without a color: no gradient.
  renderer.renderPositionAndCar(row, { place: 1, car_number: '12', class_color: null });
  assert.equal(num.style.backgroundImage, '');
});

test('LeaderboardRenderer shows a placeholder for an unknown session time', async () => {
  const { FakeDocument } = require('../helpers/dom');
  const { LeaderboardRenderer } = await import(LEADERBOARD_RENDERER);

  const document = new FakeDocument({ 'time-current': '', 'time-total': '' });
  const renderer = new LeaderboardRenderer(document);

  renderer.updateSessionTime('10:05m', '~01:01h');
  assert.equal(document.getElementById('time-current').textContent, '10:05m');
  assert.equal(document.getElementById('time-total').textContent, '~01:01h');

  // The backend sends null when the time is unknown.
  renderer.updateSessionTime(null, null);
  assert.equal(document.getElementById('time-current').textContent, '--:--');
  assert.equal(document.getElementById('time-total').textContent, '--:--');
});

test('LeaderboardRenderer shows the session laps as sent by the backend', async () => {
  const { FakeDocument } = require('../helpers/dom');
  const { LeaderboardRenderer } = await import(LEADERBOARD_RENDERER);

  const document = new FakeDocument({ 'laps-started': '', 'laps-total': '' });
  const renderer = new LeaderboardRenderer(document);

  renderer.updateSessionLaps(3, '~15.0');
  assert.equal(document.getElementById('laps-started').textContent, 3);
  assert.equal(document.getElementById('laps-total').textContent, '~15.0');

  // The backend sends null when the laps are unknown.
  renderer.updateSessionLaps(null, null);
  assert.equal(document.getElementById('laps-started').textContent, '--');
  assert.equal(document.getElementById('laps-total').textContent, '--');
});

test('LeaderboardRenderer shows the SOF, the placeholder without one', async () => {
  const { FakeDocument } = require('../helpers/dom');
  const { LeaderboardRenderer } = await import(LEADERBOARD_RENDERER);

  const document = new FakeDocument({ sof: '' });
  const renderer = new LeaderboardRenderer(document);

  renderer.updateStrengthOfField(1829);
  assert.equal(document.getElementById('sof').textContent, 1829);

  // The backend sends null in a session with AI drivers.
  renderer.updateStrengthOfField(null);
  assert.equal(document.getElementById('sof').textContent, '----');

  // No drivers with an iRating.
  renderer.updateStrengthOfField(0);
  assert.equal(document.getElementById('sof').textContent, '----');
});

test('LeaderboardRenderer shows the iRating delta sent with the car', async () => {
  const { FakeDocument } = require('../helpers/dom');
  const { LeaderboardRenderer } = await import(LEADERBOARD_RENDERER);

  const document = new FakeDocument();
  const renderer = new LeaderboardRenderer(document);

  const delta = document.createElement('div');
  const row = { querySelector: (selector) => (selector === '.ir-delta' ? delta : null) };

  const deltaOf = (car) => {
    renderer.renderIratingDelta(row, car);
    return { text: delta.textContent, classes: [...delta.classList.names].sort() };
  };

  assert.deepEqual(deltaOf({ irating_delta: 60 }), { text: '+60', classes: ['ir-delta', 'positive'] });
  assert.deepEqual(deltaOf({ irating_delta: -12 }), { text: '-12', classes: ['ir-delta', 'negative'] });
  // No delta for the driver: the placeholder.
  assert.deepEqual(deltaOf({ irating_delta: null }), { text: '--', classes: ['ir-delta'] });
});

test('LeaderboardRenderer colors the gap by the lap relation of the car', async () => {
  const { FakeDocument } = require('../helpers/dom');
  const { LeaderboardRenderer } = await import(LEADERBOARD_RENDERER);

  const document = new FakeDocument();
  const renderer = new LeaderboardRenderer(document);
  renderer.updateLapTime = () => {};
  renderer.updateGap = () => {};

  const gap = document.createElement('div');
  const row = { querySelector: (selector) => (selector === '.gap' ? gap : null) };

  const gapClasses = (car) => {
    renderer.renderGapAndLap(row, car);
    return [...gap.classList.names].sort();
  };

  assert.deepEqual(gapClasses({ lap_relation: 'ahead' }), ['ahead_lap', 'gap']);
  assert.deepEqual(gapClasses({ lap_relation: 'behind' }), ['behind_lap', 'gap']);
  // The same lap: the classes of the previous render are cleared.
  assert.deepEqual(gapClasses({ lap_relation: null }), ['gap']);
  // A car in the pits keeps its lap color.
  assert.deepEqual(
    gapClasses({ lap_relation: 'ahead', is_on_pit_road: true }),
    ['ahead_lap', 'gap', 'in-pit'],
  );
});
