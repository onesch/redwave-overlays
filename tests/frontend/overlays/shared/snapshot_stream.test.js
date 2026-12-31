const test = require('node:test');
const assert = require('node:assert/strict');

const SNAPSHOT_STREAM = '../../../../frontend/overlays/shared/snapshotStream.js';

// Stands in for the browser WebSocket; `emit()` fires its events and
// `sockets` keeps every opened connection.
function createWebSocket() {
  const sockets = [];

  class FakeWebSocket {
    constructor(url) {
      this.url = url;
      this.listeners = {};
      sockets.push(this);
    }

    addEventListener(type, handler) { this.listeners[type] = handler; }
    emit(type, event) { this.listeners[type](event); }
  }

  return { FakeWebSocket, sockets };
}

test('SnapshotStream passes every snapshot of its endpoint to the callback', async () => {
  const { SnapshotStream } = await import(SNAPSHOT_STREAM);
  const { FakeWebSocket, sockets } = createWebSocket();
  const snapshots = [];

  const stream = new SnapshotStream('/ws/radar', { WebSocketImpl: FakeWebSocket });
  stream.connect((snapshot) => snapshots.push(snapshot));

  sockets[0].emit('message', { data: '{"status":"waiting"}' });
  sockets[0].emit('message', { data: '{"status":"ok"}' });

  assert.equal(sockets[0].url, '/ws/radar');
  assert.deepEqual(snapshots, [{ status: 'waiting' }, { status: 'ok' }]);
});

test('SnapshotStream connects again after the connection is lost', async () => {
  const { SnapshotStream } = await import(SNAPSHOT_STREAM);
  const { FakeWebSocket, sockets } = createWebSocket();
  const snapshots = [];
  const errors = [];
  const pauses = [];
  let reconnect;

  const stream = new SnapshotStream('/ws/radar', {
    WebSocketImpl: FakeWebSocket,
    timer: { setTimeout: (callback, delay) => { reconnect = callback; pauses.push(delay); } },
    logger: { error: (...args) => errors.push(args) },
  });
  stream.connect((snapshot) => snapshots.push(snapshot));

  sockets[0].emit('close');
  assert.equal(sockets.length, 1);
  assert.deepEqual(pauses, [1000]);
  assert.deepEqual(errors, [['Error:', 'connection to /ws/radar lost']]);

  reconnect();
  sockets[1].emit('message', { data: '{"status":"ok"}' });
  assert.equal(sockets[1].url, '/ws/radar');
  assert.deepEqual(snapshots, [{ status: 'ok' }]);
});
