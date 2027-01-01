"use strict";

(() => {
    const display = document.getElementById("timer-display");
    if (!display || display.dataset.running !== "true") {
        return;
    }

    const original = Number(display.dataset.elapsed);
    if (!Number.isFinite(original) || original < 0) {
        return;
    }

    // This display is only a preview. The server calculates the saved duration.
    const loadedAt = performance.now();

    function update() {
        const total = Math.floor(original + Math.max(0, performance.now() - loadedAt) / 1000);
        const hours = Math.floor(total / 3600);
        const minutes = Math.floor((total % 3600) / 60);
        const seconds = total % 60;
        display.textContent = [hours, minutes, seconds]
            .map(value => String(value).padStart(2, "0"))
            .join(":");
    }

    update();
    window.setInterval(update, 250);
    document.addEventListener("visibilitychange", update);
})();
