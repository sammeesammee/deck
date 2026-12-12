const Api = {
  socket: null,

  // Update the persistent footer status message
  log(message) {
    const logEl = document.getElementById("log");
    if (logEl) {
      logEl.innerText = message;
    }
  },

  // Initialize persistent WebSocket connection to the host PC
  connectAudioSocket() {
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const wsUrl = `${protocol}//${window.location.host}/ws`;

    this.socket = new WebSocket(wsUrl);

    this.socket.onopen = () => {
      this.log("Audio Sync: Connected");
    };

    this.socket.onmessage = (event) => {
      const payload = JSON.parse(event.data);
      if (payload.type === "state" && Array.isArray(payload.channels)) {
        Mixer.syncChannels(payload.channels);
      }
    };

    this.socket.onclose = () => {
      this.log("Audio Sync: Reconnecting...");
      setTimeout(() => this.connectAudioSocket(), Config.wsReconnectDelay);
    };

    this.socket.onerror = () => {
      this.socket.close();
    };
  },

  // Send JSON payload to the PC Audio Server over WebSocket
  sendAudioCommand(payload) {
    if (this.socket && this.socket.readyState === WebSocket.OPEN) {
      this.socket.send(JSON.stringify(payload));
    }
  },

  // Dispatch HTTP GET command to the LED controller
  sendLedCommand(path) {
    const fullUrl = Config.ledEndpoint + path;
    this.log(`[LED] ${path}`);

    if (!Config.ledTestMode) {
      fetch(fullUrl).catch(() => {
        this.log("Connection error (LED)");
      });
    }
  }
};