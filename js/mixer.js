const Mixer = {
  draggingId: null,
  dragReleaseTimer: null,

  // Synchronize DOM channel strips with real-time Windows audio state
  syncChannels(channels) {
    const board = document.getElementById("mixer-board");
    if (!board) return;

    const incomingIds = new Set(channels.map((ch) => ch.id));

    // 1. Remove strips for closed applications
    board.querySelectorAll(".channel-strip").forEach((strip) => {
      if (!incomingIds.has(strip.dataset.id)) {
        strip.remove();
      }
    });

    // 2. Create or update existing strips
    let structureChanged = false;
    channels.forEach((ch) => {
      let strip = this._findStripById(board, ch.id);

      if (!strip) {
        strip = this._createChannelElement(ch);
        board.appendChild(strip);
        structureChanged = true;
      } else {
        this._updateChannelElement(strip, ch);
      }
    });

    if (structureChanged) {
      this.resizeFaders();
    }
  },

  // Locate a strip safely regardless of special characters in executable paths
  _findStripById(board, id) {
    const strips = board.querySelectorAll(".channel-strip");
    for (const strip of strips) {
      if (strip.dataset.id === id) {
        return strip;
      }
    }
    return null;
  },

  // Build a new analog fader strip DOM element
  _createChannelElement(ch) {
    const strip = document.createElement("div");
    strip.className = "channel-strip";
    strip.dataset.id = ch.id;

    strip.innerHTML = `
      <div class="channel-header">
        <img class="channel-icon" src="${ch.icon}" alt="">
        <div class="channel-title" title="${ch.name}">${ch.name}</div>
        <div class="channel-val">${ch.volume}%</div>
      </div>
      <div class="fader-track-area">
        <div class="fader-ticks"></div>
        <input type="range" class="v-fader" min="0" max="100" value="${ch.volume}">
      </div>
      <button class="btn-mute ${ch.muted ? "muted" : ""}">
        ${ch.muted ? "MUTED" : "MUTE"}
      </button>
    `;

    const slider = strip.querySelector(".v-fader");
    const valLabel = strip.querySelector(".channel-val");
    const muteBtn = strip.querySelector(".btn-mute");

    // Lock external updates while finger is dragging this fader
    const startDrag = () => {
      clearTimeout(this.dragReleaseTimer);
      this.draggingId = ch.id;
    };

    const endDrag = () => {
      clearTimeout(this.dragReleaseTimer);
      this.dragReleaseTimer = setTimeout(() => {
        this.draggingId = null;
      }, 300);
    };

    slider.addEventListener("pointerdown", startDrag);
    slider.addEventListener("touchstart", startDrag, { passive: true });
    slider.addEventListener("pointerup", endDrag);
    slider.addEventListener("touchend", endDrag);
    slider.addEventListener("pointercancel", endDrag);

    slider.addEventListener("input", () => {
      const newVal = parseInt(slider.value, 10);
      valLabel.innerText = `${newVal}%`;
      Api.sendAudioCommand({
        type: "set_volume",
        id: ch.id,
        volume: newVal
      });
    });

    muteBtn.addEventListener("click", () => {
      const nextMuted = !muteBtn.classList.contains("muted");
      muteBtn.classList.toggle("muted", nextMuted);
      muteBtn.innerText = nextMuted ? "MUTED" : "MUTE";
      Api.sendAudioCommand({
        type: "set_mute",
        id: ch.id,
        muted: nextMuted
      });
    });

    return strip;
  },

  // Update volume and mute state on an existing strip
  _updateChannelElement(strip, ch) {
    const slider = strip.querySelector(".v-fader");
    const valLabel = strip.querySelector(".channel-val");
    const muteBtn = strip.querySelector(".btn-mute");

    // Skip slider overwrite if user is currently dragging this channel
    if (this.draggingId !== ch.id) {
      slider.value = ch.volume;
      valLabel.innerText = `${ch.volume}%`;
    }

    muteBtn.classList.toggle("muted", ch.muted);
    muteBtn.innerText = ch.muted ? "MUTED" : "MUTE";
  },

  // Dynamically adjust rotated fader travel distance to match container height
  resizeFaders() {
    const trackAreas = document.querySelectorAll(".fader-track-area");
    trackAreas.forEach((area) => {
      const fader = area.querySelector(".v-fader");
      if (fader && area.clientHeight > 0) {
        fader.style.width = `${Math.max(70, area.clientHeight - 14)}px`;
      }
    });
  }
};