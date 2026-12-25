import { SnapshotStream } from '../shared/snapshotStream.js';
import { TrackMapRenderer } from './track-mapRenderer.js';
import { TrackMapUpdater } from './track-mapUpdater.js';

const stream = new SnapshotStream('/ws/track-map');
const renderer = new TrackMapRenderer(document);
const updater = new TrackMapUpdater(stream, renderer);

updater.start();
