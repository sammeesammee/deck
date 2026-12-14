document.addEventListener("DOMContentLoaded", () => {
  // 1. Start real-time WebSocket connection for Audio Mixer sync
  Api.connectAudioSocket();

  // 2. Navigation buttons (Home cards, Submenu cards & Back buttons)
  document.querySelectorAll("[data-target]").forEach((btn) => {
    btn.addEventListener("click", () => {
      Navigation.showView(btn.dataset.target, btn.dataset.title || null);
    });
  });

  // 3. Direct action buttons (LED controls)
  document.querySelectorAll("[data-path]").forEach((btn) => {
    btn.addEventListener("click", () => {
      Api.sendLedCommand(btn.dataset.path);
    });
  });

  // 4. LED brightness slider
  const lumSlider = document.getElementById("lum");
  if (lumSlider) {
    lumSlider.addEventListener("input", () => {
      const value = lumSlider.value;
      const labelEl = document.getElementById(lumSlider.dataset.label);
      if (labelEl) {
        labelEl.innerText = `${value}%`;
      }
      Api.sendLedCommand(`/set?ch=lum&val=${value}`);
    });
  }

  // 5. Recalculate fader dimensions on window/orientation resize
  window.addEventListener("resize", () => Mixer.resizeFaders());
  window.musicController = new MusicController();
});