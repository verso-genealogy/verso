"use strict";
(function () {
  // R6: the block the owner pastes back. `data` is the page's JSON block, `state` maps a target to {key, own}.
  function ownJson(own) {
    // JSON string; every `"` inside it is written as the escape \u0022, so only the two delimiters are literal quotes.
    var s = JSON.stringify(own).slice(1, -1).replace(/[\u0085\u00a0\u2028\u2029]/g, function (c) {
      return "\\u" + ("0000" + c.charCodeAt(0).toString(16)).slice(-4);
    }).replace(/\\(.)/g, function (m, c) {
      return c === '"' ? "\\u0022" : m;
    });
    return '"' + s + '"';
  }
  function formatBlock(data, state, copiedIso) {
    var lines = ["proofsheet-v1 " + data.id + " " + data.rev + " " + data.hash, "copied " + copiedIso];
    data.targets.forEach(function (target) {
      var st = state[target] || {};
      var key = st.key || null;
      var own = st.own && st.own.trim() ? st.own : null;
      var parts = [];
      if (key) parts.push(key);
      if (own !== null) parts.push("own=" + ownJson(own));
      lines.push(target + ": " + (parts.length ? parts.join(" ") : "—"));
    });
    return lines.join("\n");
  }
  globalThis.proofsheet = { formatBlock: formatBlock };
  if (typeof module !== "undefined" && module.exports) module.exports = globalThis;
  if (typeof document === "undefined") return;

  var data = JSON.parse(document.getElementById("proofsheet-data").textContent);
  var state = {};
  var memory = {};
  function storageKey(target) {
    return "proofsheet:v1:" + data.id + ":" + data.rev + ":" + data.hash + ":" + target;
  }
  function load(target) {
    var raw = null;
    try { raw = localStorage.getItem(storageKey(target)); } catch (e) { raw = memory[target] || null; }
    if (!raw) return {};
    try { return JSON.parse(raw) || {}; } catch (e) { return {}; }
  }
  function save(target) {
    var raw = JSON.stringify({ key: state[target].key || null, own: state[target].own || null });
    try { localStorage.setItem(storageKey(target), raw); } catch (e) { memory[target] = raw; }
  }
  function box(target) { return document.querySelector('.answer[data-target="' + target + '"]'); }
  function show(target) {
    var b = box(target), st = state[target];
    b.querySelectorAll('input[type=radio]').forEach(function (r) { r.checked = r.value === st.key; });
    var ta = b.querySelector("textarea");
    if (ta) ta.value = st.own || "";
  }
  data.targets.forEach(function (target) {
    state[target] = load(target);
    var b = box(target);
    show(target);
    b.addEventListener("change", function (ev) {
      if (ev.target.type === "radio") { state[target].key = ev.target.value; save(target); }
    });
    var ta = b.querySelector("textarea");
    if (ta) ta.addEventListener("input", function () { state[target].own = ta.value.trim() ? ta.value : null; save(target); });
    var clr = b.querySelector(".clear");
    if (clr) clr.addEventListener("click", function () { state[target] = {}; save(target); show(target); });
  });

  function isoLocal(d) {
    function p(n) { return (n < 10 ? "0" : "") + n; }
    var off = -d.getTimezoneOffset(), sign = off < 0 ? "-" : "+";
    off = Math.abs(off);
    return d.getFullYear() + "-" + p(d.getMonth() + 1) + "-" + p(d.getDate()) + "T" + p(d.getHours()) + ":" +
      p(d.getMinutes()) + ":" + p(d.getSeconds()) + sign + p(Math.floor(off / 60)) + ":" + p(off % 60);
  }
  document.getElementById("copy").addEventListener("click", function () {
    var text = formatBlock(data, state, isoLocal(new Date()));
    var answered = data.targets.filter(function (x) { return state[x].key || (state[x].own && state[x].own.trim()); }).length;
    var status = document.getElementById("status");
    function ok() { status.textContent = data.ui.copied.replace("{n}", answered); }
    function fallback() {
      status.textContent = data.ui.failed;
      var box = document.getElementById("fallback");
      box.value = text; box.hidden = false; box.focus(); box.select();
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(ok, fallback);
    } else { fallback(); }
  });
})();
