// Load a page of the backend into a window with an empty cache. Electron can
// keep the files of a previous app version there, and they do not work with
// the current backend.
async function loadPage(win, route) {
  try {
    await win.webContents.session.clearCache();
  } catch (error) {
    console.error('Failed to clear the window cache:', error);
  }

  // The window can be closed while the cache is being cleared
  if (!win.isDestroyed()) {
    win.loadURL(`http://127.0.0.1:8000/${route}`);
  }
}

module.exports = { loadPage };
