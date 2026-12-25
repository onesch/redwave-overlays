import { SnapshotStream } from '../shared/snapshotStream.js';
import { RadarRenderer } from './radarRenderer.js';
import { RadarUpdater } from './radarUpdater.js';

const stream = new SnapshotStream('/ws/radar');
const renderer = new RadarRenderer(document);
const updater = new RadarUpdater(stream, renderer);

updater.start();
