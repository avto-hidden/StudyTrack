const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

function submit(message, answer) {
    let listener, cancelled = false, prompt = null;
    const document = { addEventListener(event, handler) {
        assert.equal(event, "submit");
        listener = handler;
    } };
    const window = { confirm(text) { prompt = text; return answer; } };
    const script = fs.readFileSync(path.join(__dirname, "../static/confirm.js"), "utf8");
    vm.runInNewContext(script, { document, window });
    listener({
        target: { dataset: message ? { confirm: message } : {} },
        preventDefault() { cancelled = true; }
    });
    return { cancelled, prompt };
}

test("delete confirmation cancels if the user declines", () => {
    assert.deepEqual(submit("Delete?", false), { cancelled: true, prompt: "Delete?" });
});
test("accepted confirmation permits submitting the form", () => {
    assert.deepEqual(submit("Delete?", true), { cancelled: false, prompt: "Delete?" });
});
test("normal forms do not trigger confirmation", () => {
    assert.deepEqual(submit(null, false), { cancelled: false, prompt: null });
});
