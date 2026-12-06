// City Maker 3 × On the Run: English patch. The page's moving parts: the section
// tabs, the screenshots on the PSP and its buttons, the full-size viewer, the
// install steps for the visitor's computer, and the background colours.
(function () {
  "use strict";

  var root = document.documentElement;
  root.classList.add("js");
  var $$ = function (sel) { return Array.prototype.slice.call(document.querySelectorAll(sel)); };

  /* ---------- Colours: SELECT and triangle cycle through six ---------- */
  function nextTheme() {
    var n = ((Number(root.dataset.theme) || 1) % 6) + 1;
    root.dataset.theme = String(n);
    try { localStorage.setItem("mm3t-colour", String(n)); } catch (e) { /* private mode */ }
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.content = getComputedStyle(root).getPropertyValue("--theme").trim();
  }

  /* ---------- Section tabs: one section at a time, named in the address (#install) ---------- */
  var tabs = $$('.xmb-tabs [role="tab"]');
  function selectTab(id, focus) {
    var found = tabs.some(function (t) { return t.getAttribute("aria-controls") === id; });
    if (!found) id = tabs[0].getAttribute("aria-controls");
    tabs.forEach(function (t) {
      var on = t.getAttribute("aria-controls") === id;
      t.setAttribute("aria-selected", on ? "true" : "false");
      t.tabIndex = on ? 0 : -1;
      document.getElementById(t.getAttribute("aria-controls")).hidden = !on;
      if (on && focus) t.focus();
    });
    return id;
  }
  function go(id, focus) {
    id = selectTab(id, focus);
    if (location.hash.slice(1) !== id) history.replaceState(null, "", id === "game" ? location.pathname + location.search : "#" + id);
  }
  tabs.forEach(function (t, i) {
    t.addEventListener("click", function () { go(t.getAttribute("aria-controls")); });
    t.addEventListener("keydown", function (e) {
      var step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (e.key === "Home") step = -i; else if (e.key === "End") step = tabs.length - 1 - i;
      if (step === undefined) return;
      e.preventDefault();
      go(tabs[(i + step + tabs.length) % tabs.length].getAttribute("aria-controls"), true);
    });
  });
  // Links to a section (#install) switch to it instead of scrolling.
  document.addEventListener("click", function (e) {
    var a = e.target.closest('a[href^="#"]');
    if (!a) return;
    e.preventDefault();
    go(a.getAttribute("href").slice(1));
  });
  window.addEventListener("hashchange", function () { selectTab(location.hash.slice(1)); });
  selectTab(location.hash.slice(1));

  /* ---------- Screenshots: the PSP, the grid and the viewer share one list ---------- */
  var links = $$("#gallery a");
  var shots = links.map(function (a) {
    return { src: a.getAttribute("href"), title: a.dataset.title, alt: a.querySelector("img").alt };
  });

  var psp = document.querySelector(".psp");
  var screen = document.getElementById("screen");
  var caption = document.getElementById("screen-caption");
  var screenImgs = [screen.querySelector("img")];
  shots.slice(1).forEach(function (s) {
    var img = document.createElement("img");
    img.src = s.src; img.alt = s.alt; img.width = 960; img.height = 544;
    img.loading = "lazy"; img.decoding = "async";
    screen.insertBefore(img, caption);
    screenImgs.push(img);
  });
  caption.setAttribute("aria-live", "polite");

  var cur = 0;
  function show(i) {
    cur = (i + shots.length) % shots.length;
    screenImgs.forEach(function (img, k) {
      img.classList.toggle("is-on", k === cur);
      img.setAttribute("aria-hidden", k === cur ? "false" : "true");
    });
    links.forEach(function (a, k) { if (k === cur) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current"); });
    caption.textContent = shots[cur].title;
  }
  show(0);

  // A screenshot picked in the grid goes on the PSP.
  links.forEach(function (a, i) {
    a.addEventListener("click", function (e) {
      if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey) return;
      e.preventDefault();
      show(i);
    });
  });

  // Lay the 480 × 272 screen onto the photo's screen, which is seen at an angle. The
  // corners were measured on the photo, as shares of its width and height.
  var CORNERS = [[.26432, .10268], [.78593, .24643], [.71457, .79286], [.18593, .63036]]; // TL TR BR BL
  var photo = psp.querySelector(".psp-photo");
  function placeScreen() {
    var w = photo.clientWidth, h = photo.clientHeight;
    if (!w || !h) return;
    var p = CORNERS.map(function (c) { return [c[0] * w, c[1] * h]; });
    // Unit square to quadrilateral (Heckbert), then scaled down to 480 × 272.
    var x0 = p[0][0], y0 = p[0][1], x1 = p[1][0], y1 = p[1][1], x2 = p[2][0], y2 = p[2][1], x3 = p[3][0], y3 = p[3][1];
    var dx1 = x1 - x2, dx2 = x3 - x2, dx3 = x0 - x1 + x2 - x3;
    var dy1 = y1 - y2, dy2 = y3 - y2, dy3 = y0 - y1 + y2 - y3;
    var den = dx1 * dy2 - dx2 * dy1;
    var g = (dx3 * dy2 - dx2 * dy3) / den, k = (dx1 * dy3 - dx3 * dy1) / den;
    var a = x1 - x0 + g * x1, b = x3 - x0 + k * x3, d = y1 - y0 + g * y1, e = y3 - y0 + k * y3;
    var SW = 480, SH = 272;
    var m = [a / SW, d / SW, 0, g / SW, b / SH, e / SH, 0, k / SH, 0, 0, 1, 0, x0, y0, 0, 1];
    screen.style.transform = "matrix3d(" + m.map(function (v) { return +v.toFixed(8); }).join(",") + ")";
    screen.classList.add("is-placed");
  }
  if (photo.complete) placeScreen(); else photo.addEventListener("load", placeScreen);
  if ("ResizeObserver" in window) new ResizeObserver(placeScreen).observe(photo);
  else window.addEventListener("resize", placeScreen);

  // The PSP's buttons.
  psp.addEventListener("click", function (e) {
    var b = e.target.closest("[data-act]");
    if (!b) return;
    var act = b.dataset.act;
    if (act === "prev" || act === "next") show(cur + (act === "next" ? 1 : -1));
    else if (act === "open") openViewer(cur);
    else if (act === "theme") nextTheme();
    else if (act === "home") go("game");
  });
  screen.addEventListener("click", function () { openViewer(cur); });

  // Left and right change the screenshot, unless a tab or a choice has the keyboard.
  document.addEventListener("keydown", function (e) {
    if (viewer.open || e.altKey || e.ctrlKey || e.metaKey) return;
    if (document.activeElement && document.activeElement.closest("[role=tablist],[role=radiogroup],input,textarea,select")) return;
    if (e.key === "ArrowRight") show(cur + 1);
    else if (e.key === "ArrowLeft") show(cur - 1);
  });

  /* ---------- The full-size viewer ---------- */
  var viewer = document.getElementById("viewer");
  var vImg = document.getElementById("viewer-img");
  var vTitle = document.getElementById("viewer-title");
  var vCount = document.getElementById("viewer-count");
  var vIndex = 0, opener = null;

  function viewerShow(i) {
    vIndex = (i + shots.length) % shots.length;
    vImg.src = shots[vIndex].src;
    vImg.alt = shots[vIndex].alt;
    vTitle.textContent = shots[vIndex].title;
    vCount.textContent = (vIndex + 1) + " / " + shots.length;
  }
  function openViewer(i) {
    if (typeof viewer.showModal !== "function") { window.location.href = shots[i].src; return; }
    opener = document.activeElement;
    viewerShow(i);
    viewer.showModal();
  }
  viewer.addEventListener("close", function () {
    show(vIndex); // the PSP keeps the last one looked at
    if (opener && opener.focus) opener.focus();
  });
  viewer.addEventListener("click", function (e) {
    var b = e.target.closest("[data-v]");
    if (!b) return;
    if (b.dataset.v === "close") viewer.close();
    else viewerShow(vIndex + (b.dataset.v === "next" ? 1 : -1));
  });
  viewer.addEventListener("keydown", function (e) {
    if (e.key === "ArrowRight") { e.preventDefault(); viewerShow(vIndex + 1); }
    else if (e.key === "ArrowLeft") { e.preventDefault(); viewerShow(vIndex - 1); }
  });

  /* ---------- Install: the steps for the visitor's computer ---------- */
  var osButtons = $$(".os-pick [data-os]");
  function pickOS(os, focus) {
    osButtons.forEach(function (b) {
      var on = b.dataset.os === os;
      b.setAttribute("aria-checked", on ? "true" : "false");
      b.tabIndex = on ? 0 : -1;
      if (on && focus) b.focus();
    });
    $$(".steps [data-os]").forEach(function (el) { el.hidden = el.dataset.os !== os; });
  }
  osButtons.forEach(function (b, i) {
    b.addEventListener("click", function () { pickOS(b.dataset.os); });
    b.addEventListener("keydown", function (e) {
      var step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
      if (step === undefined) return;
      e.preventDefault();
      pickOS(osButtons[(i + step + osButtons.length) % osButtons.length].dataset.os, true);
    });
  });
  var platform = (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || "";
  var mobile = /Android|iPhone|iPad|iPod/i.test(navigator.userAgent || "");
  pickOS(/Mac/i.test(platform) && !mobile ? "macos" : /Linux/i.test(platform) && !mobile ? "linux" : "windows");

  /* ---------- Copy the SHA-1 ---------- */
  $$("[data-copy]").forEach(function (b) {
    b.addEventListener("click", function () {
      var text = document.getElementById(b.dataset.copy).textContent;
      var done = function () { b.textContent = "Copied"; setTimeout(function () { b.textContent = "Copy"; }, 1600); };
      if (navigator.clipboard) navigator.clipboard.writeText(text).then(done, function () {});
    });
  });
})();
