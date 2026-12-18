// Smoke-test rendering and navigation without accessing a user's browser storage.
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const assert = require("node:assert/strict");

module.exports = function checkApp() {
  const source = fs.readFileSync(path.join(__dirname, "..", "index.html"), "utf8");
  const scripts = [...source.matchAll(/<script>([\s\S]*?)<\/script>/g)];
  assert.equal(scripts.length, 1);
  const elements = new Map(), events = new Map();
  function element(id) {
    if (id === "logovid") return null;
    if (!elements.has(id)) {
      const classes = new Set();
      elements.set(id, {
        id, dataset: {}, style: {}, innerHTML: "", textContent: "", value: "",
        querySelectorAll: () => [],
        classList: {
          toggle(name, force) {
            const on = force === undefined ? !classes.has(name) : force;
            if (on) classes.add(name); else classes.delete(name);
            return on;
          },
          contains: name => classes.has(name),
          remove: name => classes.delete(name),
          add: name => classes.add(name)
        },
        setAttribute(name, value) { this[name] = value; }
      });
    }
    return elements.get(id);
  }
  const document = {
    getElementById: element,
    querySelector: element,
    querySelectorAll: () => [],
    addEventListener: (name, fn) => events.set("document:" + name, fn),
    activeElement: null
  };
  const context = {
    document, URL, URLSearchParams,
    location: new URL("https://planstra.ru/?section=swot"),
    localStorage: { getItem: () => null, setItem: () => {} },
    setTimeout: () => 1, clearTimeout: () => {},
    scrollTo: () => {},
    addEventListener: (name, fn) => events.set(name, fn)
  };
  context.window = context;
  context.history = {
    pushState: (_, __, url) => { context.location = new URL(url, context.location); }
  };
  vm.createContext(context);
  const run = code => vm.runInContext(code, context);
  run(scripts[0][1]);
  assert.equal(run("current"), "swot");
  assert.match(element("content").innerHTML, /SWOT/);
  assert.match(element("content").innerHTML, /\/metodiki\/swot-analiz\.html/);
  assert.doesNotMatch(element("nav").innerHTML, /class="nidx"/);
  run('navigateSection("pest")');
  assert.equal(context.location.searchParams.get("section"), "pest");
  assert.equal(run("current"), "pest");
  context.location = new URL("https://planstra.ru/?section=swot");
  events.get("popstate")();
  assert.equal(run("current"), "swot");
  run('navigateSection("start")');
  assert.equal(context.location.searchParams.has("section"), false);
  assert.match(element("content").innerHTML, /Конструктор бренд-стратегии/);
  assert.equal(run('SECTIONS.filter(s => s.guide).length'), 45);
  return "App rendering, section links and history passed";
};
