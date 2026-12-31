// Pause before the next connection attempt, in milliseconds.
const RECONNECT_DELAY_MS = 1000;

// Receives the snapshots the backend sends to one overlay over a WebSocket.
export class SnapshotStream {
    constructor(endpoint, {
        WebSocketImpl = globalThis.WebSocket,
        timer = globalThis,
        logger = console,
    } = {}) {
        this.endpoint = endpoint;
        this.WebSocketImpl = WebSocketImpl;
        this.timer = timer;
        this.logger = logger;
    }

    // Pass every snapshot to the callback and stay connected to the backend.
    connect(onSnapshot) {
        // The relative URL is resolved against the page, so the backend that
        // served the overlay also sends its data.
        const socket = new this.WebSocketImpl(this.endpoint);

        socket.addEventListener('message', (event) => {
            onSnapshot(JSON.parse(event.data));
        });

        // Also fired after a failed connection attempt.
        socket.addEventListener('close', () => {
            this.logger.error('Error:', `connection to ${this.endpoint} lost`);
            this.timer.setTimeout(
                () => this.connect(onSnapshot),
                RECONNECT_DELAY_MS,
            );
        });
    }
}
