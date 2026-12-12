/* BugBundle capture snippet (no dependencies).
 *
 * Paste into the page console (or inject via your own tooling) on a page
 * where a bug is visible, describe the bug when prompted, then run
 * window.__bugbundle.copy() to put a capture JSON on the clipboard.
 * Save that JSON and build a bundle:
 *
 *   python3 tools/bugbundle/bugbundle.py build capture.json --out bug-bundle
 *
 * Notes: console entries are only captured after this snippet runs;
 * network failures come from PerformanceResourceTiming sizes (a failed
 * resource with size 0). Screenshots are out of scope for a snippet:
 * attach one with --screenshot when building the bundle.
 */
(function () {
  var consoleLog = [];
  ["error", "warn", "warning"].forEach(function (level) {
    var orig = console[level] && console[level].bind(console);
    if (!orig) return;
    console[level] = function () {
      try { consoleLog.push({ level: level === "warn" ? "warning" : level, text: Array.prototype.slice.call(arguments).map(String).join(" ").slice(0, 500) }); } catch (e) {}
      orig.apply(null, arguments);
    };
  });
  // Uncaught errors bypass console.error entirely; capture them too.
  window.addEventListener("error", function (ev) {
    consoleLog.push({ level: "error", text: ((ev.message || "Uncaught error") + " @ " + (ev.filename || "") + ":" + (ev.lineno || "")).slice(0, 500) });
  });
  window.addEventListener("unhandledrejection", function (ev) {
    var r = ev.reason;
    consoleLog.push({ level: "error", text: ("Unhandled rejection: " + ((r && r.message) || String(r))).slice(0, 500) });
  });
  var lastElement = null;
  document.addEventListener("click", function (ev) {
    var el = ev.target, path = [];
    while (el && el.nodeType === 1 && path.length < 6) {
      var s = el.tagName.toLowerCase();
      if (el.id) s += "#" + el.id;
      else if (el.className && typeof el.className === "string") s += "." + el.className.trim().split(/\s+/).slice(0, 2).join(".");
      path.unshift(s); el = el.parentElement;
    }
    lastElement = { path: path.join(" > "), text: (ev.target.innerText || "").trim().slice(0, 120) };
  }, true);

  function collect(reporterText) {
    var failed = [];
    try {
      performance.getEntriesByType("resource").forEach(function (r) {
        // Zero sizes also mean Timing-Allow-Origin masking on successful
        // cross-origin resources — observable status is "unknown", not failure.
        if (r.transferSize === 0 && r.decodedBodySize === 0) failed.push({ method: "GET", url: r.name, status: "unknown" });
      });
    } catch (e) {}
    return {
      reporter_text: reporterText || "",
      url: location.href,
      timestamp: new Date().toISOString(),
      user_agent: navigator.userAgent,
      viewport: { width: innerWidth, height: innerHeight },
      element: lastElement,
      console: consoleLog.slice(-50),
      network: failed
    };
  }

  window.__bugbundle = {
    collect: collect,
    copy: function (text) {
      var json = JSON.stringify(collect(text));
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(json);
      else { var ta = document.createElement("textarea"); ta.value = json; document.body.appendChild(ta); ta.select(); document.execCommand("copy"); ta.remove(); }
      return json;
    }
  };
})();
