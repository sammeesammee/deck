/**
 * LED Sync & Zone Controller
 * Handles touch color wheel, zone exclusion pills, brightness, and throttled API calls.
 */
class LedController {
    constructor() {
        this.state = {
            power: true,
            color: { r: 0, g: 170, b: 255 },
            brightness: 80, // Percentage (0-100)
            zones: {
                desk: true,
                pc: true,
                room: true
            }
        };

        this.lastSentTime = 0;
        this.throttleMs = 80;
        this.pendingTimer = null;
        this.isDragging = false;

        this.canvas = document.getElementById("sync-color-wheel");
        this.puck = document.getElementById("sync-wheel-puck");
        this.powerBtn = document.getElementById("sync-power-btn");
        this.brightnessSlider = document.getElementById("sync-brightness");
        this.brightnessLabel = document.getElementById("sync-brightness-val");
        this.zoneButtons = document.querySelectorAll(".zone-pill");
        this.presetButtons = document.querySelectorAll(".color-preset");

        if (this.canvas) {
            this.init();
        }
    }

    init() {
        this.drawColorWheel();
        this.bindWheelEvents();
        this.bindControls();
        this.updatePuckFromRgb(this.state.color.r, this.state.color.g, this.state.color.b);
        this.syncUiState();
    }

    drawColorWheel() {
        const ctx = this.canvas.getContext("2d");
        const size = this.canvas.width;
        const radius = size / 2;

        ctx.clearRect(0, 0, size, size);

        // Draw full 360-degree hue spectrum
        for (let angle = 0; angle < 360; angle++) {
            const startAngle = ((angle - 1) * Math.PI) / 180;
            const endAngle = ((angle + 1) * Math.PI) / 180;

            ctx.beginPath();
            ctx.moveTo(radius, radius);
            ctx.arc(radius, radius, radius, startAngle, endAngle);
            ctx.closePath();
            ctx.fillStyle = `hsl(${angle}, 100%, 50%)`;
            ctx.fill();
        }

        // Overlay radial white gradient for saturation control
        const satGradient = ctx.createRadialGradient(radius, radius, 0, radius, radius, radius);
        satGradient.addColorStop(0, "rgba(255, 255, 255, 1)");
        satGradient.addColorStop(1, "rgba(255, 255, 255, 0)");

        ctx.fillStyle = satGradient;
        ctx.beginPath();
        ctx.arc(radius, radius, radius, 0, Math.PI * 2);
        ctx.fill();
    }

    bindWheelEvents() {
        const handlePointer = (e) => {
            const rect = this.canvas.getBoundingClientRect();
            const radius = rect.width / 2;
            const cx = rect.left + radius;
            const cy = rect.top + radius;

            let dx = e.clientX - cx;
            let dy = e.clientY - cy;
            const dist = Math.hypot(dx, dy);

            // Clamp coordinates to wheel boundary for smooth edge dragging
            if (dist > radius) {
                dx = (dx / dist) * radius;
                dy = (dy / dist) * radius;
            }

            const clampedDist = Math.min(dist, radius);
            const hue = ((Math.atan2(dy, dx) * 180) / Math.PI + 360) % 360;
            const saturation = clampedDist / radius;

            this.state.color = this.hsvToRgb(hue, saturation, 1);

            // Auto-enable power when user actively picks a color
            if (!this.state.power) {
                this.state.power = true;
                this.syncUiState();
            }

            this.movePuck(radius + dx, radius + dy);
            this.sendSyncCommand(false);
        };

        this.canvas.addEventListener("pointerdown", (e) => {
            this.isDragging = true;
            this.canvas.setPointerCapture(e.pointerId);
            handlePointer(e);
        });

        this.canvas.addEventListener("pointermove", (e) => {
            if (!this.isDragging) return;
            handlePointer(e);
        });

        const endDrag = (e) => {
            if (!this.isDragging) return;
            this.isDragging = false;
            if (this.canvas.hasPointerCapture(e.pointerId)) {
                this.canvas.releasePointerCapture(e.pointerId);
            }
            // Force final state transmission on finger lift
            this.sendSyncCommand(true);
        };

        this.canvas.addEventListener("pointerup", endDrag);
        this.canvas.addEventListener("pointercancel", endDrag);
    }

    bindControls() {
        // Master Power Toggle
        this.powerBtn?.addEventListener("click", () => {
            this.state.power = !this.state.power;
            this.syncUiState();
            this.sendSyncCommand(true);
        });

        // Brightness Slider
        this.brightnessSlider?.addEventListener("input", (e) => {
            this.state.brightness = parseInt(e.target.value, 10);
            if (this.brightnessLabel) {
                this.brightnessLabel.textContent = `${this.state.brightness}%`;
            }
            this.sendSyncCommand(false);
        });

        this.brightnessSlider?.addEventListener("change", () => {
            this.sendSyncCommand(true);
        });

        // Zone Exclusion Pills (Desk, PC, Room)
        this.zoneButtons.forEach((btn) => {
            btn.addEventListener("click", () => {
                const zone = btn.dataset.zone;
                if (!zone || !(zone in this.state.zones)) return;

                this.state.zones[zone] = !this.state.zones[zone];
                btn.classList.toggle("active", this.state.zones[zone]);
            });
        });

        // Quick Presets
        this.presetButtons.forEach((btn) => {
            btn.addEventListener("click", () => {
                const r = parseInt(btn.dataset.r, 10);
                const g = parseInt(btn.dataset.g, 10);
                const b = parseInt(btn.dataset.b, 10);

                this.state.color = { r, g, b };
                this.state.power = true;
                this.syncUiState();
                this.updatePuckFromRgb(r, g, b);
                this.sendSyncCommand(true);
            });
        });
    }

    movePuck(x, y) {
        if (!this.puck) return;
        const { r, g, b } = this.state.color;
        this.puck.style.transform = `translate(${x}px, ${y}px)`;
        this.puck.style.backgroundColor = `rgb(${r}, ${g}, ${b})`;
    }

    updatePuckFromRgb(r, g, b) {
        const { h, s } = this.rgbToHsv(r, g, b);
        const radius = this.canvas.width / 2;
        const angleRad = (h * Math.PI) / 180;
        const dist = s * radius;

        const x = radius + Math.cos(angleRad) * dist;
        const y = radius + Math.sin(angleRad) * dist;
        this.movePuck(x, y);
    }

    syncUiState() {
        if (this.powerBtn) {
            this.powerBtn.classList.toggle("active", this.state.power);
            this.powerBtn.textContent = this.state.power ? "ON" : "OFF";
        }
        if (this.brightnessSlider) {
            this.brightnessSlider.value = this.state.brightness;
        }
        if (this.brightnessLabel) {
            this.brightnessLabel.textContent = `${this.state.brightness}%`;
        }
    }

    sendSyncCommand(force = false) {
        const now = Date.now();
        clearTimeout(this.pendingTimer);

        if (!force && now - this.lastSentTime < this.throttleMs) {
            this.pendingTimer = setTimeout(() => this.sendSyncCommand(true), this.throttleMs);
            return;
        }

        this.lastSentTime = now;

        const activeZones = Object.keys(this.state.zones).filter((z) => this.state.zones[z]);
        if (activeZones.length === 0) return;

        const payload = {
            zones: activeZones,
            power: this.state.power,
            color: this.state.color,
            brightness: this.state.brightness
        };

        fetch("/api/led/sync", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        }).catch((err) => console.error("LED sync request failed:", err));
    }

    hsvToRgb(h, s, v) {
        const c = v * s;
        const x = c * (1 - Math.abs(((h / 60) % 2) - 1));
        const m = v - c;
        let r = 0, g = 0, b = 0;

        if (h < 60) [r, g, b] = [c, x, 0];
        else if (h < 120) [r, g, b] = [x, c, 0];
        else if (h < 180) [r, g, b] = [0, c, x];
        else if (h < 240) [r, g, b] = [0, x, c];
        else if (h < 300) [r, g, b] = [x, 0, c];
        else [r, g, b] = [c, 0, x];

        return {
            r: Math.round((r + m) * 255),
            g: Math.round((g + m) * 255),
            b: Math.round((b + m) * 255)
        };
    }

    rgbToHsv(r, g, b) {
        r /= 255; g /= 255; b /= 255;
        const max = Math.max(r, g, b);
        const min = Math.min(r, g, b);
        const d = max - min;
        let h = 0;
        const s = max === 0 ? 0 : d / max;

        if (d !== 0) {
            if (max === r) h = ((g - b) / d + (g < b ? 6 : 0)) * 60;
            else if (max === g) h = ((b - r) / d + 2) * 60;
            else h = ((r - g) / d + 4) * 60;
        }
        return { h, s, v: max };
    }
}