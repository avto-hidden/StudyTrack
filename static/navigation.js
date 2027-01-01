(() => {
    const toggle = document.getElementById("menu-toggle");
    const navigation = document.getElementById("workspace-navigation");
    const brand = document.querySelector(".sidebar-brand");

    // Progressive enhancement: keep all links visible without JavaScript.
    if (!toggle || !navigation || !window.matchMedia) return;

    const compact = window.matchMedia("(max-width: 1024px)");

    function setOpen(open, restoreFocus = false) {
        if (!open && restoreFocus) toggle.focus();
        navigation.hidden = !open;
        toggle.setAttribute("aria-expanded", String(open));
    }

    function syncLayout() {
        if (compact.matches) {
            toggle.hidden = false;
            setOpen(false, navigation.contains(document.activeElement));
        } else {
            navigation.hidden = false;
            toggle.setAttribute("aria-expanded", "true");
            if (document.activeElement === toggle && brand) brand.focus();
            toggle.hidden = true;
        }
    }

    toggle.addEventListener("click", () => {
        if (compact.matches) setOpen(navigation.hidden);
    });

    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape" && compact.matches && !navigation.hidden) {
            setOpen(false, true);
        }
    });

    if (compact.addEventListener) {
        compact.addEventListener("change", syncLayout);
    } else if (compact.addListener) {
        compact.addListener(syncLayout);
    }

    syncLayout();
})();
