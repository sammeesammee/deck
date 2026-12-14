const Navigation = {
  // Switch active view and trigger view-specific layout updates
  showView(viewName, customTitle = null) {
    document.querySelectorAll(".view").forEach((viewEl) => {
      viewEl.classList.remove("active");
    });

    const targetView = document.getElementById(`view-${viewName}`);
    if (targetView) {
      targetView.classList.add("active");
      Api.log(`View: ${viewName.toUpperCase()}`);
    }

    // Update dynamic header title if provided (used by the shared WIP view)
    if (viewName === "wip" && customTitle) {
      const titleEl = document.getElementById("wip-title");
      if (titleEl) {
        titleEl.innerText = customTitle;
      }
    }

    if (viewName === "audio") {
      Mixer.resizeFaders();
    }

    if (viewName === "music" && window.musicController) {
      window.musicController.refreshState();
    }
  }
};