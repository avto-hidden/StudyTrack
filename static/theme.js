(function () {

    const STORAGE_KEY = "studytrack-theme";

    let currentTheme = "dark";

    try {
        const savedTheme = localStorage.getItem(STORAGE_KEY);

        if (savedTheme === "light" || savedTheme === "dark") {
            currentTheme = savedTheme;
        }
    } catch (error) {
        console.warn("Unable to read theme preference.");
    }

    function applyTheme(theme) {
        document.documentElement.dataset.theme = theme;
    }

    applyTheme(currentTheme);

    document.addEventListener("DOMContentLoaded", function () {

        const form = document.getElementById("theme-form");

        if (!form) {
            return;
        }

        const choices = form.elements.namedItem("theme");
        const status = document.getElementById("theme-status");

        choices.value = currentTheme;

        form.addEventListener("submit", function (event) {

            event.preventDefault();

            const selectedTheme = choices.value;

            if (selectedTheme !== "light" &&
                selectedTheme !== "dark") {
                return;
            }

            currentTheme = selectedTheme;

            applyTheme(currentTheme);

            try {
                localStorage.setItem(
                    STORAGE_KEY,
                    currentTheme
                );

                status.textContent = "Preferences saved!";
            } catch (error) {
                status.textContent =
                    "Theme changed, but preferences could not be saved.";
            }

        });

    });

})();