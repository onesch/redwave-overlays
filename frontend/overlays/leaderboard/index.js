import { SnapshotStream } from '../shared/snapshotStream.js';
import { LeaderboardRenderer } from './leaderboardRenderer.js';
import { LeaderboardUpdater } from './leaderboardUpdater.js';

const stream = new SnapshotStream('/ws/leaderboard');
const renderer = new LeaderboardRenderer(document);
const updater = new LeaderboardUpdater(stream, renderer);

updater.start();
