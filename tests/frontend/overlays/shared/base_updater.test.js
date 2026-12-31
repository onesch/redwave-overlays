const test = require('node:test');
const assert = require('node:assert/strict');

const BASE_UPDATER = '../../../../frontend/overlays/shared/baseUpdater.js';

// A started updater of the radar overlay: `send()` delivers a snapshot like
// the backend would, the renderer and logger calls are recorded.
async function startUpdater(electronAPI = {}) {
  const { BaseUpdater } = await import(BASE_UPDATER);
  const rendered = [];
  const visibility = [];
  const errors = [];
  let send;

  const updater = new BaseUpdater(
    { connect: (onSnapshot) => { send = onSnapshot; } },
    {
      render: (dto) => rendered.push(dto),
      setVisible: (visible) => visibility.push(visible),
    },
    {
      overlayName: 'radar',
      electronAPI,
      logger: { error: (...args) => errors.push(args) },
    },
  );
  await updater.start();

  return { send, rendered, visibility, errors };
}

test('BaseUpdater renders the snapshots sent by the backend', async () => {
  const { send, rendered, visibility } = await startUpdater();
  const dto = { status: 'ok', location: 'track' };

  send(dto);

  assert.deepEqual(rendered, [dto]);
  assert.deepEqual(visibility, [true]);
});

test('BaseUpdater hides the overlay while iRacing is not connected', async () => {
  const { send, rendered, visibility } = await startUpdater();

  send({ status: 'waiting' });

  assert.deepEqual(rendered, []);
  assert.deepEqual(visibility, [false]);
});

test('BaseUpdater shows the overlay only in the location of the display mode', async () => {
  const { send, visibility } = await startUpdater({
    getDisplayMode: async () => 'track',
  });

  send({ status: 'ok', location: 'garage' });
  send({ status: 'ok', location: 'track' });

  assert.deepEqual(visibility, [false, true]);
});

test('BaseUpdater keeps the last picture when a snapshot has failed', async () => {
  const { send, rendered, visibility, errors } = await startUpdater();

  send({ error: 'KeyError: 3' });

  assert.deepEqual(rendered, []);
  assert.deepEqual(visibility, []);
  assert.deepEqual(errors, [['Error:', 'KeyError: 3']]);
});
