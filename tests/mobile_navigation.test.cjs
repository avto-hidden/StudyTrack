// Test the actual navigation script without external packages or a browser.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const script = fs.readFileSync(path.join(__dirname, "../static/navigation.js"), "utf8");

function simulate(isCompact, options = {}) {
    const listeners = {};
    const document = { activeElement: null };
    const attrs = { "aria-expanded": "false" };
    const toggle = {
        hidden: true,
        setAttribute(name, value) { attrs[name] = value; },
        addEventListener(name, handler) { listeners[name] = handler; },
        focus() { document.activeElement = this; }
    };
    const child = {};
    const navigation = {
        hidden: false,
        contains(element) { return element === this || element === child; }
    };
    const brand = { focus() { document.activeElement = this; } };
    document.getElementById = (id) => id === "menu-toggle" ? toggle : navigation;
    document.querySelector = () => brand;
    document.addEventListener = (name, handler) => { listeners[name] = handler; };
    const compact = {
        matches: isCompact,
        addEventListener(name, handler) { listeners[name] = handler; }
    };
    if (options.legacy) {
        delete compact.addEventListener;
        compact.addListener = handler => { listeners.change = handler; };
    }
    const window = options.noMedia ? {} : {
        matchMedia(query) {
            assert.equal(query, "(max-width: 1024px)");
            return compact;
        }
    };
    vm.runInNewContext(script, { document, window });
    return {
        document, toggle, navigation, brand, child, attrs, listeners,
        click() { listeners.click(); },
        key(key) { listeners.keydown({ key }); },
        resize(value) { compact.matches = value; listeners.change(); }
    };
}

test("compact menu is closed initially and toggles on click", () => {
    const ui = simulate(true);
    assert.equal(ui.toggle.hidden, false);
    assert.equal(ui.navigation.hidden, true);
    assert.equal(ui.attrs["aria-expanded"], "false");
    ui.click();
    assert.equal(ui.navigation.hidden, false);
    assert.equal(ui.attrs["aria-expanded"], "true");
    ui.click();
    assert.equal(ui.navigation.hidden, true);
    assert.equal(ui.attrs["aria-expanded"], "false");
});

test("Escape closes expanded navigation and restores keyboard focus", () => {
    const ui = simulate(true);
    ui.click();
    ui.document.activeElement = ui.child;
    ui.key("Enter");
    assert.equal(ui.navigation.hidden, false);
    ui.key("Escape");
    assert.equal(ui.navigation.hidden, true);
    assert.equal(ui.document.activeElement, ui.toggle);
    assert.equal(ui.attrs["aria-expanded"], "false");
});

test("desktop always exposes navigation", () => {
    const ui = simulate(false);
    assert.equal(ui.toggle.hidden, true);
    assert.equal(ui.navigation.hidden, false);
    ui.key("Escape");
    assert.equal(ui.navigation.hidden, false);
});

test("resizing from mobile to desktop never traps focus in a hidden toggle", () => {
    const ui = simulate(true);
    ui.toggle.focus();
    ui.resize(false);
    assert.equal(ui.navigation.hidden, false);
    assert.equal(ui.toggle.hidden, true);
    assert.equal(ui.document.activeElement, ui.brand);
});

test("resizing to mobile returns focus from now-hidden links", () => {
    const ui = simulate(false);
    ui.document.activeElement = ui.child;
    ui.resize(true);
    assert.equal(ui.navigation.hidden, true);
    assert.equal(ui.toggle.hidden, false);
    assert.equal(ui.document.activeElement, ui.toggle);
});

test("older browsers using addListener respond to resizing", () => {
    const ui = simulate(true, { legacy: true });
    ui.resize(false);
    assert.equal(ui.navigation.hidden, false);
    assert.equal(ui.toggle.hidden, true);
});

test("without matchMedia, navigation remains visible", () => {
    const ui = simulate(true, { noMedia: true });
    assert.equal(ui.toggle.hidden, true);
    assert.equal(ui.navigation.hidden, false);
});
