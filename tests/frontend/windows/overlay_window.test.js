const test = require('node:test');
const assert = require('node:assert/strict');
const { setImmediate: settle } = require('node:timers/promises');

const { loadFrontendModule } = require('../helpers/modules');
const { useElectronMock } = require('../helpers/electron');

const electron = useElectronMock();

test('Overlay window loads its page only after its cache is cleared', async (t) => {
  let finishClearing;
  t.mock.method(electron, 'clearCache', () => new Promise((resolve) => { finishClearing = resolve; }));
  const { createOverlay } = loadFrontendModule('windows/overlayWindow');

  const overlay = createOverlay('radar');
  await settle();
  assert.equal(overlay.loadedUrl, null);

  finishClearing();
  await settle();
  assert.equal(overlay.loadedUrl, 'http://127.0.0.1:8000/radar');
});

test('Overlay window loads its page when its cache cannot be cleared', async (t) => {
  t.mock.method(console, 'error', () => {});
  t.mock.method(electron, 'clearCache', () => Promise.reject(new Error('cache is locked')));
  const { createOverlay } = loadFrontendModule('windows/overlayWindow');

  const overlay = createOverlay('radar');
  await settle();

  assert.equal(overlay.loadedUrl, 'http://127.0.0.1:8000/radar');
  assert.equal(console.error.mock.callCount(), 1);
});

test('Overlay window closed while its cache is being cleared does not load its page', async (t) => {
  let finishClearing;
  t.mock.method(electron, 'clearCache', () => new Promise((resolve) => { finishClearing = resolve; }));
  const { createOverlay } = loadFrontendModule('windows/overlayWindow');

  const overlay = createOverlay('radar');
  overlay.destroy();
  finishClearing();
  await settle();

  assert.equal(overlay.loadedUrl, null);
});
