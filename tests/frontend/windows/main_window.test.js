const test = require('node:test');
const assert = require('node:assert/strict');
const { setImmediate: settle } = require('node:timers/promises');

const { loadFrontendModule } = require('../helpers/modules');
const { useElectronMock } = require('../helpers/electron');

const electron = useElectronMock();

test('Main window loads its page only after its cache is cleared', async (t) => {
  let finishClearing;
  t.mock.method(electron, 'clearCache', () => new Promise((resolve) => { finishClearing = resolve; }));
  const { createMainWindow } = loadFrontendModule('windows/mainWindow');

  const win = createMainWindow();
  await settle();
  assert.equal(win.loadedUrl, null);

  finishClearing();
  await settle();
  assert.equal(win.loadedUrl, 'http://127.0.0.1:8000/main');
});
