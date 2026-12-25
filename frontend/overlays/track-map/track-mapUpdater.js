import { BaseUpdater } from '../shared/baseUpdater.js';

export class TrackMapUpdater extends BaseUpdater {
    constructor(stream, renderer, options = {}) {
        super(stream, renderer, {
            ...options,
            overlayName: 'track-map',
        });
    }

    // Initialize track-map-specific settings.
    async initFeature() {
        await this.initTrackType();
    }

    // Load the selected track type and subscribe to runtime changes.
    async initTrackType() {
        const type = await this.electronAPI.getTrackType?.(
            this.overlayName
        );

        if (type) {
            this.renderer.setTrackType(type);
        }

        this.electronAPI.onTrackTypeUpdate?.((value) => {
            this.renderer.setTrackType(value);
        });
    }
}
