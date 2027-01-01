export class BaseUpdater {
    constructor(stream, renderer, {
        overlayName,
        electronAPI = globalThis.window?.electronAPI,
        logger = console,
    } = {}) {
        this.stream = stream;
        this.renderer = renderer;
        this.overlayName = overlayName;
        this.electronAPI = electronAPI ?? {};
        this.logger = logger;
        this.displayMode = 'all_time';
    }

    // Initialize shared overlay state and start receiving the overlay data.
    async start() {
        await this.initDisplayMode();
        await this.initBackgroundOpacity();
        await this.initFeature();

        this.stream.connect((dto) => this.update(dto));
    }

    // Validate and render the DTO sent by the backend.
    update(dto) {
        try {
            if (dto.error) {
                this.logger.error('Error:', dto.error);
                return;
            }
            // Hide the overlay while waiting, while the garage screen is open,
            // while the game is minimized, while its interface is hidden
            // or when display mode does not match.
            if (
                (dto.status === 'waiting' && dto.location === undefined) ||
                dto.is_garage_visible ||
                dto.is_game_minimized ||
                dto.is_ui_hidden ||
                !this.isVisible(dto.location)
            ) {
                this.renderer.setVisible(false);
                return;
            }

            // Render valid and visible overlay data.
            this.renderer.setVisible(true);
            this.renderer.render(dto);
        } catch (error) {
            this.logger.error('Error:', error);
        }
    }

    // Check whether the overlay should be visible for the current location.
    isVisible(location) {
        if (!location) return true;
        if (this.displayMode === 'all_time') return true;
        return this.displayMode === location;
    }

    // Load display mode and subscribe to runtime updates.
    async initDisplayMode() {
        if (!this.overlayName) return;

        const mode = await this.electronAPI.getDisplayMode?.(this.overlayName);
        this.displayMode = mode ?? 'all_time';

        this.electronAPI.onDisplayModeUpdate?.((value) => {
            this.displayMode = value;
        });
    }

    // Load background opacity and forward changes to the renderer.
    async initBackgroundOpacity() {
        if (!this.overlayName) return;

        const opacity = await this.electronAPI.getOverlayBgOpacity?.(this.overlayName);
        if (opacity != null) this.renderer.setBackgroundOpacity?.(opacity);

        this.electronAPI.onOverlayBgOpacityUpdate?.((value) => {
            this.renderer.setBackgroundOpacity?.(value);
        });
    }

    // Optional hook for overlay-specific initialization.
    async initFeature() {}
}
