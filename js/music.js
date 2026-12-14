/**
 * YouTube Music (Pear Desktop) Remote Controller
 */
class MusicController {
  constructor() {
    this.view = document.getElementById("view-music");
    this.coverEl = document.getElementById("music-cover");
    this.titleEl = document.getElementById("music-title");
    this.artistEl = document.getElementById("music-artist");

    this.prevBtn = document.getElementById("music-prev-btn");
    this.playBtn = document.getElementById("music-play-btn");
    this.nextBtn = document.getElementById("music-next-btn");
    this.likeBtn = document.getElementById("music-like-btn");

    this.searchForm = document.getElementById("music-search-form");
    this.searchInput = document.getElementById("music-search-input");
    this.searchResultsEl = document.getElementById("music-search-results");
    this.queueListEl = document.getElementById("music-queue-list");

    this.pollTimer = null;

    if (this.view) {
      this.init();
    }
  }

  init() {
    this.prevBtn?.addEventListener("click", () => this.sendCommand("previous"));
    this.playBtn?.addEventListener("click", () => this.sendCommand("toggle-play"));
    this.nextBtn?.addEventListener("click", () => this.sendCommand("next"));

    this.likeBtn?.addEventListener("click", async () => {
      this.likeBtn.classList.toggle("liked");
      await this.sendCommand("like");
    });

    this.searchForm?.addEventListener("submit", (e) => {
      e.preventDefault();
      this.performSearch();
    });

    // Poll state only while the YouTube Music view is active
    this.startPollingLoop();
  }

  startPollingLoop() {
    const tick = async () => {
      const isVisible = this.view && this.view.classList.contains("active");
      if (isVisible) {
        await this.refreshState();
      }
      this.pollTimer = setTimeout(tick, 2500);
    };
    tick();
  }

  async refreshState() {
    try {
      const resp = await fetch("/api/music/state");
      const data = await resp.json();

      if (!data.connected || !data.song) {
        this.titleEl.textContent = "Not Connected";
        this.artistEl.textContent = "Open Pear Desktop on PC";
        this.coverEl.removeAttribute("src");
        this.coverEl.classList.add("hidden");
        this.queueListEl.innerHTML = "";
        return;
      }

      const { song, queue } = data;
      this.titleEl.textContent = song.title;
      this.artistEl.textContent = song.artist;
      this.playBtn.textContent = song.isPaused ? "▶" : "⏸";

      if (song.imageSrc) {
        this.coverEl.src = song.imageSrc;
        this.coverEl.classList.remove("hidden");
      } else {
        this.coverEl.removeAttribute("src");
        this.coverEl.classList.add("hidden");
      }

      this.renderQueue(queue || []);
    } catch (err) {
      console.error("Failed to fetch music state:", err);
    }
  }

  async sendCommand(action) {
    try {
      await fetch("/api/music/command", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action })
      });
      // Refresh UI shortly after command so track/queue updates immediately
      setTimeout(() => this.refreshState(), 350);
    } catch (err) {
      console.error("Music command failed:", err);
    }
  }

  async performSearch() {
    const query = this.searchInput.value.trim();
    if (!query) {
      this.searchResultsEl.classList.add("hidden");
      return;
    }

    this.searchResultsEl.classList.remove("hidden");
    this.searchResultsEl.innerHTML = `<div class="music-item">Searching...</div>`;

    try {
      const resp = await fetch("/api/music/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query })
      });
      const data = await resp.json();
      this.renderSearchResults(data.results || []);
    } catch (err) {
      this.searchResultsEl.innerHTML = `<div class="music-item">Search failed</div>`;
    }
  }

  renderSearchResults(results) {
    if (results.length === 0) {
      this.searchResultsEl.innerHTML = `<div class="music-item">No results found</div>`;
      return;
    }

    this.searchResultsEl.innerHTML = "";
    results.forEach((item) => {
      const row = document.createElement("div");
      row.className = "music-item";
      row.innerHTML = `
        <div class="music-item-info">
          <div class="music-item-title">${this.escapeHtml(item.title)}</div>
          <div class="music-item-sub">${this.escapeHtml(item.artist)}</div>
        </div>
        <div class="add-queue-actions">
          <button class="mini-btn" data-pos="INSERT_AFTER_CURRENT_VIDEO">Next</button>
          <button class="mini-btn" data-pos="INSERT_AT_END">+ End</button>
        </div>
      `;

      row.querySelectorAll(".mini-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const pos = btn.dataset.pos;
          btn.textContent = "Added";
          await this.addToQueue(item.videoId, pos);
          setTimeout(() => {
            this.searchResultsEl.classList.add("hidden");
            this.searchInput.value = "";
          }, 500);
        });
      });

      this.searchResultsEl.appendChild(row);
    });
  }

  async addToQueue(videoId, position) {
    try {
      await fetch("/api/music/queue/add", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ videoId, position })
      });
      setTimeout(() => this.refreshState(), 450);
    } catch (err) {
      console.error("Failed to add track to queue:", err);
    }
  }

  renderQueue(queue) {
    if (queue.length === 0) {
      this.queueListEl.innerHTML = `<div class="music-item"><span class="music-item-sub">Queue is empty</span></div>`;
      return;
    }

    this.queueListEl.innerHTML = "";
    queue.forEach((track) => {
      const row = document.createElement("div");
      row.className = `music-item ${track.selected ? "active" : ""}`;
      row.innerHTML = `
        <div class="music-item-info">
          <div class="music-item-title">${this.escapeHtml(track.title)}</div>
          <div class="music-item-sub">${this.escapeHtml(track.artist)}</div>
        </div>
      `;
      this.queueListEl.appendChild(row);
    });
  }

  escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str || "";
    return div.innerHTML;
  }
}

document.addEventListener("DOMContentLoaded", () => {
  window.musicController = new MusicController();
});