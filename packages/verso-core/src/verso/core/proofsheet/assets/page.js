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
  // The letter Alt (Option) types on a key, by its place, so in any layout; Shift makes it the capital. Null for any
  // other keystroke: Ctrl and Cmd keep theirs, and AltGr is Ctrl+Alt.
  function altLetter(letters, e) {
    if (!e.altKey || e.ctrlKey || e.metaKey) return null;
    var found = letters.filter(function (x) { return x.code && x.code === e.code; })[0];
    return found ? inCase(found.letter, e.shiftKey) : null;
  }
  function inCase(letter, upper) { return upper ? letter.toUpperCase() : letter; }
  globalThis.proofsheet = { formatBlock: formatBlock, altLetter: altLetter };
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

  // Under the free answer being typed into, the letters the keyboard has not: a click types one at the caret and
  // leaves the focus where it is; so does Alt with the letter's key. Held Shift draws and types the capitals; on a
  // touch screen, which has no Shift to hold, a button turns the next letter to its capital instead.
  if (data.letters) lettersTile(data.letters, data.ui);
  function lettersTile(letters, ui) {
    var touch = matchMedia("(pointer: coarse)").matches;
    var platform = (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || "";
    var alt = /mac|iphone|ipad|ipod/i.test(platform) ? "\u2325" : "Alt+";
    var field = null, upper = false, frame = 0;
    var tile = document.createElement("div");
    tile.className = "letters" + (touch ? " touch" : "");
    tile.id = "letters";
    tile.hidden = true;
    tile.setAttribute("role", "group");
    tile.setAttribute("aria-label", ui.letters);

    function button(text, keys) {
      var b = document.createElement("button"), ch = document.createElement("span");
      b.type = "button";
      b.tabIndex = -1;
      ch.className = "ch";
      ch.textContent = text;
      b.append(ch);
      if (keys) {
        var kbd = document.createElement("kbd");
        kbd.textContent = keys;
        b.append(kbd);
      }
      tile.append(b);
      return b;
    }
    var shift = touch ? button("\u21e7", null) : null;
    if (shift) shift.title = ui.capital;
    if (shift) shift.setAttribute("aria-label", ui.capital);
    var buttons = letters.map(function (x) {
      var keys = x.code && x.key ? alt + x.key : null;
      return { letter: x.letter, keys: keys, node: button(x.letter, touch ? null : keys) };
    });
    // Drawn again in place: the button under the pointer stays the node it is.
    function draw(up) {
      upper = up;
      if (shift) shift.setAttribute("aria-pressed", String(up));
      buttons.forEach(function (b) {
        var ch = inCase(b.letter, up);
        b.node.querySelector(".ch").textContent = ch;
        if (!touch) b.node.title = (b.keys ? ui.insert_key.replace("{keys}", b.keys) : ui.insert).replace("{ch}", ch);
      });
    }
    // As if typed: the field's own listener keeps the answer, and an undo gives back what the letter replaced — which
    // only this old command does; a browser without it gets the letter with no undo.
    function type(ch) {
      if (document.execCommand("insertText", false, ch)) return;
      field.setRangeText(ch, field.selectionStart, field.selectionEnd, "end");
      field.dispatchEvent(new Event("input", { bubbles: true }));
    }
    // Beside the button under the field, or under it where there is no room: a tap meant for the button types nothing.
    // Over the field where the window, its footer or a phone's keyboard ends below.
    function place() {
      frame = 0;
      if (!field) return;
      var clear = field.parentNode.querySelector(".clear"), gap = 4;
      var beside = clear.offsetLeft + clear.offsetWidth + 12;
      var fits = beside + tile.offsetWidth <= field.offsetLeft + field.offsetWidth;
      var under = fits ? field.offsetHeight + gap : clear.offsetTop + clear.offsetHeight + 2 * gap - field.offsetTop;
      var at = field.getBoundingClientRect(), view = window.visualViewport;
      var end = document.querySelector("footer").getBoundingClientRect().top;
      if (view) end = Math.min(end, view.offsetTop + view.height);
      var below = at.top + under + tile.offsetHeight <= end || at.top - gap - tile.offsetHeight < 0;
      tile.style.left = (below && fits ? beside : field.offsetLeft) + "px";
      tile.style.top = (below ? field.offsetTop + under : field.offsetTop - gap - tile.offsetHeight) + "px";
    }
    function later() { if (field && !frame) frame = requestAnimationFrame(place); }

    var resized = new ResizeObserver(later);   // the field's own corner, dragged
    document.addEventListener("focusin", function (e) {
      if (!e.target.matches("textarea[data-own]")) return;
      field = e.target;
      field.parentNode.append(tile);
      field.setAttribute("aria-describedby", tile.id);
      tile.hidden = false;
      draw(false);
      place();
      resized.observe(field);
    });
    document.addEventListener("focusout", function (e) {
      if (e.target !== field) return;
      resized.unobserve(field);
      field.removeAttribute("aria-describedby");
      field = null;
      tile.hidden = true;
    });
    window.addEventListener("scroll", later, { passive: true });
    window.addEventListener("resize", later);
    if (window.visualViewport) {
      window.visualViewport.addEventListener("resize", later);
      window.visualViewport.addEventListener("scroll", later);
    }

    // The press, not the click, and its default refused: the field keeps its focus and its caret.
    tile.addEventListener("mousedown", function (e) {
      e.preventDefault();
      if (!field || e.button) return;
      var pressed = e.target.closest("button");
      if (pressed && pressed === shift) { draw(!upper); return; }
      var up = e.shiftKey || (touch && upper);
      buttons.forEach(function (b) { if (b.node === pressed) type(inCase(b.letter, up)); });
      draw(touch ? false : up);
    });
    function held(e) { if (field && !touch && e.shiftKey !== upper) draw(e.shiftKey); }
    tile.addEventListener("mousemove", held);
    document.addEventListener("keyup", held);
    window.addEventListener("blur", function () { if (upper) draw(false); });   // left with Shift down: no keyup comes
    document.addEventListener("keydown", function (e) {
      if (!field) return;
      held(e);
      var ch = altLetter(letters, e);
      if (ch === null) return;
      e.preventDefault();   // Option with a letter types a sign of its own on a Mac
      type(touch && upper ? ch.toUpperCase() : ch);
      if (touch) draw(false);
    });
  }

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
    function ok() { status.className = "ok"; status.textContent = data.ui.copied.replace("{n}", answered); }
    function fallback() {
      status.className = "err"; status.textContent = data.ui.failed;
      var box = document.getElementById("fallback");
      box.value = text; box.hidden = false; box.focus(); box.select();
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(ok, fallback);
    } else { fallback(); }
  });
})();
