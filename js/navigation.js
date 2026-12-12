const Navigation = {
  // Switch active view and trigger view-specific layout updates
  showView(viewName) {
    document.querySelectorAll(".view").forEach((viewEl) => {
      viewEl.classList.remove("active");
    });

    const targetView = document.getElementById(`view-${viewName}`);
    if (targetView) {
      targetView.classList.add("active");
      Api.log(`View: ${viewName.toUpperCase()}`);
    }

    if (viewName === "audio") {
      Mixer.resizeFaders();
    }
  }
};