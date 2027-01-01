const { BrowserWindow } = require('electron');
const path = require('path');
const { loadPage } = require('../utils/page_loader');
const { protectWindowShortcuts, disableZoomShortcuts } = require('../utils/keyboard_protection');

const isDev = process.env.NODE_ENV === "development";

function createMainWindow() {
  const win = new BrowserWindow({
    width: 800,
    height: 600,
    frame: false,
    resizable: isDev,
    backgroundColor: '#0a0a0a',
    autoHideMenuBar: true,
    webPreferences: {
      contextIsolation: true,
      preload: path.join(__dirname, '../preload.js'),
      partition: 'persist:main',
    },
  });

  protectWindowShortcuts(win, { allowDevTools: isDev });
  disableZoomShortcuts(win);

  loadPage(win, 'main');

  return win;
}

module.exports = { createMainWindow };
