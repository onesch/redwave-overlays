import { SnapshotStream } from '../shared/snapshotStream.js';
import { TelemetryRenderer } from './telemetryRenderer.js';
import { TelemetryUpdater } from './telemetryUpdater.js';

const stream = new SnapshotStream('/ws/telemetry');
const renderer = new TelemetryRenderer(document, window);
const updater = new TelemetryUpdater(stream, renderer);

updater.start();
