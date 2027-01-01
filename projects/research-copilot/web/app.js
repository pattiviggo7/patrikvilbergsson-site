/* Research Copilot, in the page.
   The Toast workspace loads from a static file; any other ticker, or an uploaded filing, is analysed
   by /api/research (Python, rules only, no API key). The page computes no numbers: it shows what the
   pipeline exported, and every number opens the table cell or sentence it came from.
   All text from filings is set with textContent, never as HTML. */
(function () {
  "use strict";
  var root = document.getElementById("rc-app");
  if (!root) return;

  var $ = function (id) { return document.getElementById(id); };
  var form = $("rc-form"), input = $("rc-ticker"), status = $("rc-status"), out = $("rc-out");
  var dlg = $("rc-source"), file = $("rc-file");
  var D = null, tab = "overview", freq = 3;
  var pick = null, cmpEnd = null, gMetric = null, verdicts = null, riskQ = "", docSel = null, docQ = "", testText = "";
  var DOCS = { key: null, data: null };

  function el(tag, attrs) {
    var n = document.createElement(tag);
    if (attrs) for (var k in attrs) {
      if (k === "text") n.textContent = attrs[k];
      else if (k === "cls") n.className = attrs[k];
      else if (k === "on") for (var e in attrs.on) n.addEventListener(e, attrs.on[e]);
      else if (attrs[k] !== null && attrs[k] !== undefined && attrs[k] !== false) n.setAttribute(k, attrs[k]);
    }
    for (var i = 2; i < arguments.length; i++) {
      var c = arguments[i];
      if (c === null || c === undefined || c === false) continue;
      if (Array.isArray(c)) c.forEach(function (x) { if (x) n.appendChild(typeof x === "string" ? document.createTextNode(x) : x); });
      else n.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
    }
    return n;
  }
  function fmt(v, u) {
    if (v === null || v === undefined || isNaN(v)) return "n/a";
    if (u === "pct") return (v * 100).toFixed(1) + "%";
    if (u === "USD/share") return "$" + v.toFixed(2);
    if (u === "USD") {
      var m = Math.round(Math.abs(v) / 1e6).toLocaleString("en-US");
      return (v < 0 ? "-$" : "$") + m + "m";
    }
    return Math.round(v).toLocaleString("en-US");
  }
  function track(name, data) { try { if (window.pvTrack) window.pvTrack(name, data); } catch (e) {} }
  function say(msg, bad) { status.textContent = msg; status.classList.toggle("rc-bad", !!bad); }

  /* ---------- loading ---------- */
  var busy = false;
  function load(url, label, opts) {
    if (busy) return;
    busy = true;
    root.setAttribute("aria-busy", "true");
    var t0 = Date.now();
    var tick = label === "Toast" ? null : setInterval(function () {
      var s = Math.round((Date.now() - t0) / 1000);
      say("Reading " + label + "'s latest filings from SEC EDGAR, " + s + " s (usually 5 to 15 s)\u2026");
    }, 1000);
    say(label === "Toast" ? "Loading the Toast workspace\u2026" : "Reading " + label + "'s latest filings from SEC EDGAR\u2026");
    fetch(url, opts).then(function (r) {
      return r.json().catch(function () { return { error: "The server sent an unreadable answer." }; })
        .then(function (j) { if (!r.ok && !j.error) j.error = "Something went wrong (" + r.status + ")."; return j; });
    }).then(function (j) {
      if (j.error) throw new Error(j.error);
      D = j; tab = "overview"; pick = cmpEnd = gMetric = verdicts = docSel = null; riskQ = docQ = testText = "";
      render();
      say(label === "Toast" ? "" : "Done in " + (j.seconds || Math.round((Date.now() - t0) / 100) / 10) + " s. Every number below links to its source.");
      track("copilot_run", { ticker: j.ticker || (j.upload ? "upload" : label) });
    }).catch(function (e) {
      say(e.message || "That did not work. Try another ticker or the Toast example.", true);
    }).then(function () {
      busy = false; if (tick) clearInterval(tick); root.removeAttribute("aria-busy");
    });
  }
  function runTicker(t) {
    t = (t || "").trim().toUpperCase().replace(/^\$/, "");
    if (!t) { say("Type a ticker, for example HUBS.", true); return; }
    if (t === "TOST") return load("projects/research-copilot/web/toast.json", "Toast");
    if (!/^[A-Z][A-Z0-9.\-]{0,9}$/.test(t)) { say("Type a US stock ticker, for example HUBS or AAPL.", true); return; }
    load("/api/research?ticker=" + encodeURIComponent(t), t);
  }
  form.addEventListener("submit", function (e) { e.preventDefault(); runTicker(input.value); });
  Array.prototype.forEach.call(root.querySelectorAll("[data-ticker]"), function (b) {
    b.addEventListener("click", function () { input.value = b.getAttribute("data-ticker"); runTicker(input.value); });
  });
  file.addEventListener("change", function () {
    var f = file.files && file.files[0];
    if (!f) return;
    if (f.size > 4 * 1024 * 1024) { say("That file is over 4 MB. Try the earnings release rather than the full annual report.", true); return; }
    if (!/\.(pdf|html?)$/i.test(f.name)) { say("Upload a PDF or an HTML filing.", true); return; }
    load("/api/research", f.name, { method: "POST", body: f, headers: { "X-Filename": f.name.replace(/[^A-Za-z0-9._ \-]/g, "") } });
    file.value = "";
  });

  /* ---------- rendering ---------- */
  var TABS = [["overview", "Overview"], ["changed", "What changed"], ["track", "Track record"], ["numbers", "Numbers"], ["guidance", "Guidance"], ["claims", "Commentary check"],
              ["risks", "Risks"], ["docs", "Documents"], ["report", "Report"]];
  var FLAG = ["Contradicted", "Mixed", "Differs from filing", "Definition differs"];
  var VERDICTS = ["Contradicted", "Mixed", "Differs from filing", "Definition differs", "Supported", "Matches filing", "Not checkable"];
  function render() {
    out.hidden = false;
    out.textContent = "";
    var c = D.counts;
    out.appendChild(el("div", { cls: "rc-head" },
      el("h3", { text: D.company }),
      el("p", { cls: "rc-meta", text: c.documents + (c.documents === 1 ? " document" : " SEC filings") + " \u00b7 " +
        c.figures.toLocaleString("en-US") + " figures read \u00b7 " + c.statements + " statements checked" +
        (D.upload ? " \u00b7 your upload, analysed in memory and not stored" : "") })));
    var bar = el("div", { cls: "rc-tabs", role: "tablist", "aria-label": "Research Copilot views" });
    TABS.forEach(function (t) {
      if (t[0] === "guidance" && !D.guidance.length) return;
      if (t[0] === "track" && !D.track) return;
      if (t[0] === "changed" && !D.changed) return;
      bar.appendChild(el("button", { type: "button", role: "tab", cls: "rc-tab", id: "rc-tab-" + t[0], "aria-selected": String(tab === t[0]),
        "aria-controls": "rc-panel", on: { click: function () { tab = t[0]; render(); track("copilot_tab", { tab: t[0] }); } } },
        t[1], t[0] === "claims" && c.flagged ? el("span", { cls: "rc-count", text: String(c.flagged) }) : null));
    });
    out.appendChild(bar);
    var panel = el("div", { id: "rc-panel", role: "tabpanel", "aria-labelledby": "rc-tab-" + tab, cls: "rc-panel" });
    ({ overview: overview, changed: whatChanged, track: trackRecord, numbers: numbers, guidance: guidance, claims: claims, risks: risks, docs: documents, report: report })[tab](panel);
    out.appendChild(panel);
  }

  function srcBtn(label, fn) {
    return el("button", { type: "button", cls: "rc-src", on: { click: fn } }, label);
  }
  function chip(label, on, fn, extra) {
    return el("button", { type: "button", cls: "rc-chip" + (extra ? " " + extra : ""), "aria-pressed": String(!!on), on: { click: fn } }, label);
  }
  function pct(v) { return (v >= 0 ? "+" : "") + (v * 100).toFixed(1) + "%"; }

  /* ---------- small SVG charts (no library) ---------- */
  var SVGNS = "http://www.w3.org/2000/svg";
  function svg(tag, attrs, kids) {
    var n = document.createElementNS(SVGNS, tag);
    for (var k in attrs) n.setAttribute(k, attrs[k]);
    (kids || []).forEach(function (c) { if (c) n.appendChild(c); });
    return n;
  }
  function stext(x, y, s, attrs) {
    var t = svg("text", Object.assign({ x: x, y: y }, attrs || {}));
    t.textContent = s;
    return t;
  }
  function chartW() { return Math.max(300, Math.min(1200, (out.clientWidth || 680) - 42)); }
  function ticks(lo, hi, n) {
    var span = hi - lo || Math.abs(hi) || 1, step = Math.pow(10, Math.floor(Math.log10(span / n)));
    [1, 2, 2.5, 5, 10].some(function (m) { if (span / (step * m) <= n) { step *= m; return true; } return false; });
    var out = [], v = Math.floor(lo / step + 1e-9) * step, top = Math.ceil(hi / step - 1e-9) * step;
    for (; v <= top + step * 1e-6; v += step) out.push(+v.toFixed(10));
    return out;
  }
  function axisFmt(v, unit) {
    if (unit === "pct") return (v * 100).toFixed(Math.abs(v) < 0.1 && v !== 0 ? 1 : 0) + "%";
    if (unit === "USD/share") return "$" + v.toFixed(2);
    var m = v / 1e6;
    return Math.abs(m) >= 1000 ? "$" + (m / 1000).toFixed(1).replace(/\.0$/, "") + "bn" : "$" + Math.round(m).toLocaleString("en-US") + "m";
  }
  /* Lines over ordered periods. series: [{name, cls, pts: [{x, y}]}]; xs: ordered period labels. */
  function lineChart(series, xs, unit, title) {
    var W = chartW(), H = 260, L = 56, R = 12, T = 14, B = 30;
    var ys = [];
    series.forEach(function (s) { s.pts.forEach(function (p) { ys.push(p.y); }); });
    if (!ys.length) return null;
    var lo = Math.min.apply(null, ys), hi = Math.max.apply(null, ys);
    if (unit === "pct" || lo > 0) lo = Math.min(0, lo);
    var tk = ticks(lo, hi, 5); lo = tk[0]; hi = tk[tk.length - 1];
    var X = function (i) { return L + (xs.length < 2 ? (W - L - R) / 2 : i * (W - L - R) / (xs.length - 1)); };
    var Y = function (v) { return T + (hi - v) * (H - T - B) / (hi - lo || 1); };
    var g = [];
    tk.forEach(function (v) {
      g.push(svg("line", { x1: L, x2: W - R, y1: Y(v), y2: Y(v), "class": v === 0 ? "rc-ax0" : "rc-grid" }));
      g.push(stext(L - 6, Y(v) + 4, axisFmt(v, unit), { "text-anchor": "end", "class": "rc-tick" }));
    });
    var every = Math.ceil(xs.length / Math.max(3, Math.floor((W - L) / 70)));
    xs.forEach(function (x, i) { if (i % every === 0 || i === xs.length - 1) g.push(stext(X(i), H - 8, x, { "text-anchor": "middle", "class": "rc-tick" })); });
    series.forEach(function (s) {
      var d = "", pts = [];
      s.pts.forEach(function (p) {
        var i = xs.indexOf(p.x); if (i < 0) return;
        d += (d ? "L" : "M") + X(i).toFixed(1) + "," + Y(p.y).toFixed(1);
        var c = svg("circle", { cx: X(i), cy: Y(p.y), r: 3.5, "class": "rc-dot " + s.cls });
        c.appendChild(svg("title", {}, [])).textContent = s.name + ", " + p.x + ": " + fmt(p.y, unit);
        pts.push(c);
      });
      g.push(svg("path", { d: d, "class": "rc-line " + s.cls }));
      g = g.concat(pts);
    });
    var box = el("figure", { cls: "rc-chart" });
    var root = svg("svg", { viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": title }, g);
    box.appendChild(root);
    if (series.length > 1 || series[0].name) box.appendChild(el("figcaption", { cls: "rc-legend" }, series.map(function (s) {
      return el("span", null, el("i", { cls: "rc-sw " + s.cls }), s.name);
    })));
    return box;
  }
  /* Guided ranges as bars, results as dots. items: [{x, lo, hi, act, mid}] */
  function rangeChart(items, title, midLine) {
    var W = chartW(), H = 240, L = 56, R = 12, T = 14, B = 30;
    var ys = [];
    items.forEach(function (it) { ys.push(it.lo, it.hi); if (it.act !== null && it.act !== undefined) ys.push(it.act); });
    if (!ys.length) return null;
    var tk = ticks(Math.min.apply(null, ys), Math.max.apply(null, ys), 4), lo = tk[0], hi = tk[tk.length - 1];
    if (hi === lo) { hi = lo + 1; }
    var bw = Math.min(34, (W - L - R) / items.length * 0.5);
    var X = function (i) { return L + (i + 0.5) * (W - L - R) / items.length; };
    var Y = function (v) { return T + (hi - v) * (H - T - B) / (hi - lo); };
    var g = [];
    tk.forEach(function (v) {
      g.push(svg("line", { x1: L, x2: W - R, y1: Y(v), y2: Y(v), "class": "rc-grid" }));
      g.push(stext(L - 6, Y(v) + 4, axisFmt(v, "USD"), { "text-anchor": "end", "class": "rc-tick" }));
    });
    var mid = "";
    items.forEach(function (it, i) {
      var r = svg("rect", { x: X(i) - bw / 2, y: Y(it.hi), width: bw, height: Math.max(2, Y(it.lo) - Y(it.hi)), "class": "rc-band" });
      r.appendChild(svg("title", {}, [])).textContent = it.x + ": guided " + fmt(it.lo, "USD") + " to " + fmt(it.hi, "USD");
      g.push(r);
      if (i % Math.ceil(items.length / Math.max(3, Math.floor((W - L) / 62))) === 0 || i === items.length - 1) g.push(stext(X(i), H - 8, it.x, { "text-anchor": "middle", "class": "rc-tick" }));
      if (midLine) mid += (mid ? "L" : "M") + X(i).toFixed(1) + "," + Y((it.lo + it.hi) / 2).toFixed(1);
      if (it.act !== null && it.act !== undefined) {
        var c = svg("circle", { cx: X(i), cy: Y(it.act), r: 5, "class": "rc-act" });
        c.appendChild(svg("title", {}, [])).textContent = it.x + ": actual " + fmt(it.act, "USD");
        g.push(c);
      }
    });
    if (mid) g.push(svg("path", { d: mid, "class": "rc-line s0" }));
    return el("figure", { cls: "rc-chart" }, svg("svg", { viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": title }, g));
  }

  /* ---------- Overview ---------- */
  function overview(p) {
    var kpis = el("dl", { cls: "ci-kpis rc-kpis" });
    D.tiles.forEach(function (t) {
      var m = D.metrics.filter(function (x) { return x.k === t.k && x.end === t.end && x.mo === 3; })[0];
      kpis.appendChild(el("div", null, el("dt", { text: t.label + ", " + t.p }),
        el("dd", null, m && m.ids.length ? el("button", { type: "button", cls: "rc-num", title: "Show the source",
          on: { click: function () { showMetric(m); } } }, t.v) : t.v),
        t.d ? el("dd", { cls: "rc-vs", text: t.d }) : null));
    });
    if (D.tiles.length) p.appendChild(kpis);
    if (D.changed && D.changed.lines.length) {
      p.appendChild(el("div", { cls: "rc-tr-teaser" },
        el("h4", { cls: "rc-h", text: "Since the last filing" }),
        el("p", { text: D.changed.lines.slice(0, 2).join(" ") }),
        el("button", { type: "button", cls: "rc-src", on: { click: function () { tab = "changed"; render(); track("copilot_tab", { tab: "changed" }); } } }, "See what changed, sentence by sentence")));
    }
    if (D.track && D.track.lines.length) {
      p.appendChild(el("div", { cls: "rc-tr-teaser" },
        el("h4", { cls: "rc-h", text: "Management track record" }),
        el("p", { text: D.track.lines.slice(0, 2).join(" ") }),
        el("button", { type: "button", cls: "rc-src", on: { click: function () { tab = "track"; render(); track("copilot_tab", { tab: "track" }); } } }, "See the record and the rows behind it")));
    }
    p.appendChild(el("h4", { cls: "rc-h", text: "What to look at first" }));
    var shown = D.track && D.track.lines.length ? D.insights.filter(function (i) { return !/^Results came in above|outlook raised at/.test(i[0]); }) : D.insights;
    p.appendChild(el("ul", { cls: "rc-insights" }, shown.map(function (i) {
      return el("li", null, el("strong", { text: i[0] }), " " + i[1]);
    })));
    p.appendChild(el("p", { cls: "rc-note", text: "Read by code from the filings: XBRL tags first, then the tables, checked against each other. Not investment advice." }));
  }


  /* ---------- What changed: the newest filing of each kind against the one before it ---------- */
  var KIND_LABEL = { "new": "New", removed: "Removed", reworded: "Reworded" };
  function shortTitle(t) { return t.replace(/ \(8-K Exhibit 99\.1\)/, "").replace(/^Form /, ""); }
  function redline(diff) {
    return el("span", { cls: "rc-red" }, diff.map(function (d) {
      return d[0] === "=" ? d[1] : el(d[0] === "-" ? "del" : "ins", { text: d[1] });
    }));
  }
  function changeItem(x, withTopic) {
    var li = el("li", { cls: "rc-chg rc-chg-" + x.kind });
    li.appendChild(el("span", { cls: "rc-chg-tag", text: (withTopic && x.topic ? x.topic + " \u00b7 " : "") + KIND_LABEL[x.kind] + (x.sec ? " \u00b7 " + x.sec : "") }));
    var body = x.kind === "reworded" ? redline(x.diff) : el("span", { text: x.s });
    li.appendChild(el("p", { cls: "rc-chg-s" }, body));
    li.appendChild(srcBtn(x.kind === "removed" ? "In the older filing" : "In the filing", function () { showPassage(x.pid, x.s, ""); }));
    if (x.kind === "reworded") li.appendChild(srcBtn("Before", function () { showPassage(x.was_pid, x.was, ""); }));
    return li;
  }
  function mixBar(c) {
    var parts = [["same", "Unchanged", c.same], ["numbers", "Only numbers or dates", c.numbers], ["reworded", "Reworded", c.reworded], ["new", "New", c["new"]]];
    var tot = c.sentences || 1;
    return el("div", { cls: "rc-mix" },
      el("div", { cls: "rc-mix-bar", role: "img", "aria-label": parts.map(function (x) { return x[2] + " " + x[1].toLowerCase(); }).join(", ") + " of " + c.sentences + " sentences" },
        parts.map(function (x) { return x[2] ? el("i", { cls: "rc-mix-" + x[0], style: "width:" + (x[2] / tot * 100).toFixed(2) + "%" }) : null; })),
      el("ul", { cls: "rc-mix-key" }, parts.map(function (x) {
        return el("li", null, el("b", { cls: "rc-mix-" + x[0] }), x[1] + " ", el("strong", { text: String(x[2]) }));
      }).concat([el("li", null, "Removed ", el("strong", { text: String(c.removed) }))])));
  }
  function whatChanged(p) {
    var C = D.changed;
    p.appendChild(el("p", { cls: "rc-lead", text: "What is different in the newest filings, each compared with the one before it of the same kind." }));
    if (C.lines.length) p.appendChild(el("ul", { cls: "rc-insights" }, C.lines.map(function (l) { return el("li", { text: l }); })));

    var first = [];
    C.filings.forEach(function (f) { f.lead.forEach(function (x) { first.push([f, x]); }); });
    if (first.length) {
      p.appendChild(el("h4", { cls: "rc-h", text: "Read these first" }));
      p.appendChild(el("p", { cls: "rc-note rc-tight", text: "New, removed or reworded sentences on topics analysts check before anything else: regulators and lawsuits, management changes, guidance, one off items, restructuring, write downs, deals, segments and accounting." }));
      p.appendChild(el("ul", { cls: "rc-chgs" }, first.map(function (fx) {
        var li = changeItem(fx[1], true);
        li.firstChild.textContent = fx[1].topic + " \u00b7 " + KIND_LABEL[fx[1].kind] + " in the " + fx[0].name;
        return li;
      })));
    }

    if (C.figures.length) {
      var f0 = C.figures[0];
      p.appendChild(el("h4", { cls: "rc-h", text: "The numbers: " + f0.p_now + " against " + f0.p_prev }));
      var body = el("tbody");
      C.figures.forEach(function (r) {
        var m = function (end, v, ids) {
          var mm = D.metrics.filter(function (x) { return x.k === r.k && x.mo === 3 && x.p === end; })[0];
          return mm ? el("button", { type: "button", cls: "rc-num", on: { click: function () { showMetric(mm); } } }, fmt(v, r.u)) : fmt(v, r.u);
        };
        var chg = r.u === "pct" ? ((r.now - r.prev) * 100 >= 0 ? "+" : "") + ((r.now - r.prev) * 100).toFixed(1) + " pts"
          : (r.prev > 0 ? pct(r.now / r.prev - 1) : "");
        body.appendChild(el("tr", null, el("td", { text: D.labels[r.k] }),
          el("td", { cls: "num" }, m(r.p_prev, r.prev)), el("td", { cls: "num" }, m(r.p_now, r.now)),
          el("td", { cls: "num", text: chg }),
          el("td", { cls: "num", text: r.g_now != null ? Math.round(r.g_prev * 100) + "% \u2192 " + Math.round(r.g_now * 100) + "%" : "" })));
      });
      p.appendChild(el("div", { cls: "table-wrap rc-table" }, el("table", null, el("thead", null, el("tr", null,
        ["Metric", f0.p_prev, f0.p_now, "Quarter on quarter", "Growth vs a year earlier"].map(function (h, i) { return el("th", { cls: i ? "num" : null, text: h }); }))), body)));
    }

    if (C.guidance.length) {
      p.appendChild(el("h4", { cls: "rc-h", text: "Guidance in the " + shortTitle(C.guidance_doc) }));
      var GN = { Raised: "raised", Lowered: "lowered", Narrowed: "narrowed", Widened: "widened", Initiated: "first given", Maintained: "kept", "Not repeated": "not repeated" };
      p.appendChild(el("ul", { cls: "rc-insights" }, C.guidance.map(function (g) {
        return el("li", null, el("strong", { text: g.metric + ", " + g.target + ": " }), (GN[g.status] || g.status.toLowerCase()) + ", ",
          el("button", { type: "button", cls: "rc-num", title: "Show the sentence", on: { click: function () { showPassage(g.pid, null, ""); } } },
            g.lo === g.hi ? fmt(g.lo, "USD") : fmt(g.lo, "USD") + " to " + fmt(g.hi, "USD")));
      })));
    }
    if (C.risk.length) {
      p.appendChild(el("h4", { cls: "rc-h", text: C.risk.length + " risk factor heading" + (C.risk.length > 1 ? "s" : "") + " new, reworded or dropped in the newest report" }));
      var rl = el("ul", { cls: "rc-insights" }, C.risk.slice(0, 8).map(function (r) {
        return el("li", null, el("strong", { text: r.status + ": " }), r.pid ? el("button", { type: "button", cls: "rc-link", on: { click: function () { showPassage(r.pid, null, ""); } } }, r.h) : r.h);
      }));
      p.appendChild(rl);
      if (C.risk.length > 8) p.appendChild(el("details", { cls: "rc-more" }, el("summary", { text: "The other " + (C.risk.length - 8) }),
        el("ul", { cls: "rc-insights" }, C.risk.slice(8).map(function (r) { return el("li", null, el("strong", { text: r.status + ": " }), r.h); }))));
    } else if (C.risk_note) p.appendChild(el("p", { cls: "rc-note", text: C.risk_note }));
    if (C.flags) p.appendChild(el("p", null, C.flags + " statement" + (C.flags > 1 ? "s" : "") + " in the newest filings disagree" + (C.flags > 1 ? "" : "s") + " with the reported figures. ",
      el("button", { type: "button", cls: "rc-src", on: { click: function () { tab = "claims"; render(); } } }, "See the Commentary check")));

    C.filings.forEach(function (f) {
      p.appendChild(el("h4", { cls: "rc-h", text: "The wording: " + shortTitle(f.to.t) + " against " + shortTitle(f.from.t) }));
      p.appendChild(mixBar(f.counts));
      [["new", "new sentences"], ["removed", "removed sentences"], ["reworded", "reworded sentences, marked up"]].forEach(function (g) {
        var xs = f[g[0]], n = f.counts[g[0]];
        if (!n) return;
        p.appendChild(el("details", { cls: "rc-more" }, el("summary", { text: "All " + n + " " + g[1] + (n > xs.length ? " (first " + xs.length + " shown)" : "") }),
          el("ul", { cls: "rc-chgs" }, xs.map(function (x) { return changeItem(x, false); }))));
      });
    });

    p.appendChild(el("details", { cls: "rc-more rc-gap" }, el("summary", { text: "How this is compared, and what it cannot tell you" }),
      el("ul", { cls: "rc-insights" },
        el("li", { text: "The newest earnings release is compared with the previous release, and the newest 10-Q or 10-K with the previous report of the same form (a 10-K with the 10-K a year before)." }),
        el("li", { text: "The narrative text is split into sentences. Numbers, dates and period words are masked first, so \u201csix months ended June 30\u201d and \u201cnine months ended September 30\u201d count as the same words. Tables are left to the Numbers tab." }),
        el("li", { text: "\u201cRead these first\u201d picks sentences by topic words. It can miss a change worded in an unusual way and can pick up a sentence that only mentions a topic, so the full lists are kept below it." }),
        el("li", { text: "A new sentence says what the company chose to say now, not that something happened this quarter, and a removed sentence is not always a reversal." }))));
  }

  /* ---------- Track record: how management's words compared with what it reported. Counts, not a grade. ---------- */
  function trackRecord(p) {
    var T = D.track, S = T.statements, n = T.judged, o = T.outcomes, R = T.revisions || {};
    p.appendChild(el("p", { cls: "rc-lead", text: "How management's guidance and statements compared with what the company later reported." }));
    if (T.small) p.appendChild(el("p", { cls: "rc-warn", text: n ? "Only " + n + " guided period" + (n === 1 ? " has" : "s have") + " a reported result in these filings: too few to read a pattern into." :
      (D.guidance.length ? "The guidance found here has no reported result yet, so there is no record to judge." :
      "No guidance range was found in these filings: some companies give none, and some give it in a form the reader does not recognise yet (see How this is counted).") }));
    var nUp = R.Raised || 0, nDown = R.Lowered || 0, nRev = Object.keys(R).reduce(function (a, k) { return a + R[k]; }, 0);
    var kp = el("dl", { cls: "ci-kpis rc-kpis" });
    var add = function (label, value, sub) { kp.appendChild(el("div", null, el("dt", { text: label }), el("dd", { text: value }), sub ? el("dd", { cls: "rc-vs", text: sub }) : null)); };
    if (n) {
      add("Results above the final guided range", o["Above range"] + " of " + n, o["Below range"] ? o["Below range"] + " below it" : "none below it");
      add("Average result vs guided midpoint", pct(T.avg_vs_mid), "final range given before each result");
    }
    if (nRev) add("Updates to an earlier range", nUp + " raised, " + nDown + " lowered", nRev - nUp - nDown ? (nRev - nUp - nDown) + " kept or reshaped" : "of " + nRev + " updates");
    if (S.checked) add("Statements that disagree with the figures", S.disagree + " of " + S.checked, S.definition ? S.definition + " use the company's own definition" : "");
    if (kp.childNodes.length) p.appendChild(kp);

    if (n) {
      p.appendChild(el("h4", { cls: "rc-h", text: o["Above range"] === n ? "Every result came in above the range management gave" : o["Below range"] ? "Results fell below the guided range " + o["Below range"] + " of " + n + " times" : "Results against the final guided midpoint" }));
      var max = Math.max.apply(null, T.rows.map(function (r) { return Math.abs(r.vs_mid || 0); }).concat([0.01]));
      var anyNeg = T.rows.some(function (r) { return r.vs_mid < 0; }), half = anyNeg ? 50 : 100;
      p.appendChild(el("div", { cls: "rc-div", role: "list", "aria-label": "Result versus guided midpoint, by period" }, T.rows.map(function (r) {
        var w = Math.abs(r.vs_mid || 0) / max * half;
        return el("div", { cls: "rc-div-row", role: "listitem" },
          el("span", { cls: "rc-div-l", text: r.target + " \u00b7 " + r.metric }),
          el("span", { cls: "rc-div-t" + (anyNeg ? " two" : "") }, el("i", { cls: r.vs_mid < 0 ? "neg" : "", style: (r.vs_mid < 0 ? "right:50%;" : "left:" + (anyNeg ? 50 : 0) + "%;") + "width:" + w.toFixed(1) + "%" })),
          el("span", { cls: "num" + (r.vs_mid < 0 ? " neg" : ""), text: pct(r.vs_mid) }));
      })));
      p.appendChild(el("p", { cls: "rc-note rc-tight", text: anyNeg ? "Each bar: the reported result against the midpoint of the last range given before it. Right of the centre line is above the midpoint." : "Each bar: how far the reported result came in above the midpoint of the last range given before it." }));

      var revised = T.rows.some(function (r) { return r.updates; });
      var body = el("tbody");
      T.rows.slice().reverse().forEach(function (r) {
        var rg = function (lo, hi) { return lo === hi ? fmt(lo, "USD") : fmt(lo, "USD") + " to " + fmt(hi, "USD"); };
        body.appendChild(el("tr", null,
          el("td", { text: r.metric }), el("td", { text: r.target }),
          el("td", { cls: "num" }, el("button", { type: "button", cls: "rc-num", title: "Show the sentence", on: { click: function () { showPassage(r.first_pid, null, ""); } } }, rg(r.first_lo, r.first_hi)),
            el("span", { cls: "rc-sub", text: r.first_filed })),
          revised ? el("td", { cls: "num" }, r.updates ? el("button", { type: "button", cls: "rc-num", title: "Show the sentence", on: { click: function () { showPassage(r.pid, null, ""); } } }, rg(r.lo, r.hi)) : "same",
            r.updates ? el("span", { cls: "rc-sub", text: r.updates + (r.updates === 1 ? " update" : " updates") }) : null) : null,
          el("td", { cls: "num" }, r.afig && D.figures[r.afig] ? el("button", { type: "button", cls: "rc-num", on: { click: function () { showFigure(r.afig); } } }, fmt(r.actual, "USD")) : fmt(r.actual, "USD")),
          el("td", { cls: "num", text: pct(r.vs_mid) }),
          revised ? el("td", { cls: "num", text: r.updates ? pct(r.first_vs_mid) : "same" }) : null,
          el("td", { cls: "rc-out-" + r.outcome.split(" ")[0].toLowerCase(), text: r.outcome })));
      });
      p.appendChild(el("div", { cls: "table-wrap rc-table" }, el("table", null, el("thead", null, el("tr", null,
        (revised ? ["Metric", "Period", "First range", "Final range", "Result", "vs final midpoint", "vs first midpoint", "Outcome"]
                 : ["Metric", "Period", "Guided range", "Result", "vs midpoint", "Outcome"]).map(function (h, i, a) {
          return el("th", { cls: i >= 2 && i < a.length - 1 ? "num" : null, text: h });
        }))), body)));
      if (!revised) p.appendChild(el("p", { cls: "rc-note rc-tight", text: "No range for these periods was changed before the result came out, so the first and final ranges are the same." }));
    }
    if (T.pending && T.pending.length) {
      p.appendChild(el("h4", { cls: "rc-h", text: "Still open: outlooks already revised" }));
      T.pending.forEach(function (pd) {
        p.appendChild(el("p", { cls: "rc-path" }, el("strong", { text: pd.target + " " + pd.metric + ": " }), pd.path.map(function (x, i) {
          return el("span", null, i ? " \u2192 " : "", el("button", { type: "button", cls: "rc-num", title: x.status + " on " + x.filed, on: { click: function () { showPassage(x.pid, null, ""); } } },
            x.lo === x.hi ? fmt(x.lo, "USD") : fmt(x.lo, "USD") + " to " + fmt(x.hi, "USD")), el("span", { cls: "rc-sub", text: shortDate(x.filed) }));
        })));
      });
    }
    p.appendChild(el("details", { cls: "rc-more rc-gap" }, el("summary", { text: "How this is counted, and what it cannot tell you" }),
      el("ul", { cls: "rc-insights" },
        el("li", { text: "Guidance is read by rules from the earnings releases in the filings shown under Documents (about a year): ranges written in sentences or under an outlook heading. Ranges only in tables, and per share guidance, are not read." }),
        el("li", { text: "Each period is judged on the last range given before its result, as analysts usually do, and also on the first range, because a range raised three times and then beaten says less than a first range beaten." }),
        el("li", { text: "Statements are the Commentary check's verdicts. \u201cOwn definition\u201d means the company states a standard measure on its own basis, which it is allowed to do; the tab shows its definition beside each one." }),
        el("li", { text: "This is a record, not a rating: beating guidance can mean a strong quarter or a cautious range, and a year of filings is a short window." }))));
  }

  /* ---------- Numbers: trend chart, period table, period comparison ---------- */
  var CHART_SKIP = { shares_diluted: 1, cash: 1, cap_software: 1, eps_diluted: 1 };
  function numbers(p) {
    var seg = el("div", { cls: "rc-seg", role: "group", "aria-label": "Period" });
    [[3, "Quarterly"], [12, "Annual"]].forEach(function (o) {
      seg.appendChild(el("button", { type: "button", "aria-pressed": String(freq === o[0]), on: { click: function () { freq = o[0]; cmpEnd = null; render(); } } }, o[1]));
    });
    p.appendChild(seg);
    var rows = D.metrics.filter(function (m) { return m.mo === freq; });
    var by = {};
    rows.forEach(function (m) { by[m.k + "|" + m.end] = m; });
    var allEnds = Array.from(new Set(rows.filter(function (m) { return m.k === "revenue"; }).map(function (m) { return m.end; }))).sort();
    if (!allEnds.length) allEnds = Array.from(new Set(rows.map(function (m) { return m.end; }))).sort();
    if (!allEnds.length) { p.appendChild(el("p", { cls: "rc-note", text: "No " + (freq === 3 ? "quarterly" : "annual") + " figures in these documents." })); return; }
    var label = function (e) { var a = rows.filter(function (m) { return m.end === e; })[0]; return a ? a.p : e; };

    // trend chart
    var avail = D.table.filter(function (k) { return !CHART_SKIP[k] && rows.some(function (m) { return m.k === k; }); });
    if (!pick) {
      pick = ["operating_margin", "adj_ebitda_margin", "sbc_pct_revenue"].filter(function (k) { return avail.indexOf(k) >= 0; });
      if (!pick.length) pick = avail.slice(0, 1);
    }
    var shown = pick.filter(function (k) { return avail.indexOf(k) >= 0; });
    var unitOf = function (k) { var m = rows.filter(function (x) { return x.k === k; })[0]; return m && m.u; };
    var unit = shown.length ? unitOf(shown[0]) : null;
    var plotted = shown.filter(function (k) { return unitOf(k) === unit; });
    p.appendChild(el("h4", { cls: "rc-h", text: "Trend" }));
    var picker = el("div", { cls: "rc-chips", role: "group", "aria-label": "Metrics on the chart" });
    avail.forEach(function (k) {
      picker.appendChild(chip(D.labels[k] || k, shown.indexOf(k) >= 0, function () {
        var i = pick.indexOf(k);
        if (i >= 0) pick.splice(i, 1); else pick.push(k);
        render();
      }));
    });
    var chartEnds = allEnds.slice(freq === 3 ? -12 : -6);
    var ch = plotted.length ? lineChart(plotted.map(function (k, i) {
      return { name: D.labels[k] || k, cls: "s" + (i % 5), pts: chartEnds.filter(function (e) { return by[k + "|" + e]; }).map(function (e) { return { x: label(e), y: by[k + "|" + e].v }; }) };
    }), chartEnds.map(label), unit, "Trend of the chosen metrics") : null;
    if (ch) p.appendChild(ch); else p.appendChild(el("p", { cls: "rc-note", text: "Pick a metric to chart it." }));
    if (plotted.length < shown.length) p.appendChild(el("p", { cls: "rc-note", text: "The chart shows one kind of number at a time: " +
      (unit === "pct" ? "percentages" : "dollar amounts") + ". Untick those to chart the others." }));
    p.appendChild(el("details", { cls: "rc-more" }, el("summary", { text: "Choose metrics (" + shown.length + " shown)" }), picker));

    // period table
    var ends = allEnds.slice(freq === 3 ? -6 : -4);
    p.appendChild(el("h4", { cls: "rc-h", text: "Every figure, by period" }));
    var head = el("tr", null, el("th", { text: "Metric" }), ends.map(function (e) { return el("th", { cls: "num", text: label(e) }); }));
    var body = el("tbody");
    D.table.forEach(function (k) {
      if (!ends.some(function (e) { return by[k + "|" + e]; })) return;
      body.appendChild(el("tr", null, el("td", { text: D.labels[k] || k }), ends.map(function (e) {
        var m = by[k + "|" + e];
        if (!m) return el("td", { cls: "num rc-na", text: "\u2013" });
        return el("td", { cls: "num" + (m.v < 0 ? " neg" : "") }, numBtn(m));
      })));
    });
    p.appendChild(el("div", { cls: "table-wrap rc-table" }, el("table", null, el("thead", null, head), body)));
    p.appendChild(el("p", { cls: "rc-note" }, "Click any number to see where it came from. ",
      el("span", { cls: "rc-key rc-computed", text: "Underlined" }), " numbers are computed from reported lines (margins, free cash flow, Q4 as full year less nine months)."));

    // period comparison
    if (!cmpEnd || allEnds.indexOf(cmpEnd) < 0) cmpEnd = allEnds[allEnds.length - 1];
    var before = function (e, lo, hi) {  // the latest period ending lo to hi days earlier (52/53 week years drift)
      var t = new Date(e).getTime();
      return allEnds.filter(function (x) { var d = (t - new Date(x).getTime()) / 864e5; return d >= lo && d <= hi; }).pop() || null;
    };
    var pq = freq === 3 ? before(cmpEnd, 70, 125) : null, ya = before(cmpEnd, 340, 390);
    var sel = el("select", { id: "rc-cmp-end", on: { change: function () { cmpEnd = sel.value; render(); } } },
      allEnds.slice().reverse().map(function (e) { var o = el("option", { value: e, text: label(e) }); if (e === cmpEnd) o.selected = true; return o; }));
    var cmpCols = (freq === 3 ? [["the prior quarter", pq]] : []).concat([[freq === 3 ? "a year earlier" : "the year before", ya]]).filter(function (c) { return c[1]; });
    p.appendChild(el("h4", { cls: "rc-h" }, "Compare ", el("label", { "for": "rc-cmp-end", cls: "sr-only", text: "Period" }), sel,
      cmpCols.length ? " with " + cmpCols.map(function (c) { return c[0]; }).join(" and ") : ""));
    var cb = el("tbody");
    D.table.forEach(function (k) {
      var a = by[k + "|" + cmpEnd];
      if (!a) return;
      var tds = [el("td", { text: D.labels[k] || k }), el("td", { cls: "num" }, numBtn(a))];
      cmpCols.forEach(function (c) {
        var b = by[k + "|" + c[1]];
        if (!b) { tds.push(el("td", { cls: "num rc-na", text: "\u2013" }), el("td", { cls: "num rc-na", text: "" })); return; }
        var ch = a.u === "pct" ? ((Math.round(a.v * 1000) - Math.round(b.v * 1000)) / 10).toFixed(1) + " pts" :
          b.v > 0 ? Math.round((a.v / b.v - 1) * 100) + "%" : "";
        if (ch && ch.charAt(0) !== "-" && ch.indexOf("0.0 ") !== 0 && ch !== "0%") ch = "+" + ch;
        tds.push(el("td", { cls: "num" }, numBtn(b)), el("td", { cls: "num" + (ch.charAt(0) === "-" ? " neg" : ""), text: ch }));
      });
      tds.push(el("td", { cls: "rc-how", text: a.how === "reported" ? (a.agree > 1 ? a.agree + " sources agree" : "reported") : a.how === "derived" ? "derived" : "computed" }));
      cb.appendChild(el("tr", null, tds));
    });
    var ch2 = [el("th", { text: "Metric" }), el("th", { cls: "num", text: label(cmpEnd) })];
    cmpCols.forEach(function (c) { ch2.push(el("th", { cls: "num", text: label(c[1]) }), el("th", { cls: "num", text: "Change" })); });
    ch2.push(el("th", { text: "How" }));
    p.appendChild(el("div", { cls: "table-wrap rc-table" }, el("table", null, el("thead", null, el("tr", null, ch2)), cb)));
    p.appendChild(el("p", { cls: "rc-note", text: "\u201cSources agree\u201d counts the independent reads (inline XBRL tags and parsed tables, across filings) that give the same value." }));
  }
  function numBtn(m) {
    return el("button", { type: "button", cls: "rc-num rc-" + m.how,
      title: m.how === "computed" ? "Computed: " + m.f : m.how === "derived" ? "Derived: " + m.f : "Reported in the filings",
      on: { click: function () { showMetric(m); } } }, fmt(m.v, m.u));
  }

  /* ---------- Guidance ---------- */
  function guidance(p) {
    var names = Array.from(new Set(D.guidance.map(function (g) { return g.short; })));
    if (!gMetric || names.indexOf(gMetric) < 0) gMetric = names[0];
    if (names.length > 1) {
      var sel = el("select", { id: "rc-g-metric", on: { change: function () { gMetric = sel.value; render(); } } },
        names.map(function (n) { var o = el("option", { value: n, text: n }); if (n === gMetric) o.selected = true; return o; }));
      p.appendChild(el("p", { cls: "rc-pick" }, el("label", { "for": "rc-g-metric", text: "Metric " }), sel));
    }
    var G = D.guidance.filter(function (g) { return g.short === gMetric; });
    var latestAll = D.guidance.filter(function (g) { return g.latest && /range$/.test(g.outcome); });
    if (latestAll.length) {
      var above = latestAll.filter(function (g) { return g.outcome === "Above range"; }).length;
      var below = latestAll.filter(function (g) { return g.outcome === "Below range"; }).length;
      p.appendChild(el("p", { cls: "rc-lead", text: "Across all guided metrics, results landed above the range " + above + " of " + latestAll.length +
        " times" + (below ? " and below it " + below + " times." : ", and never below it.") }));
    }
    // quarterly guides: the final range for each quarter against the result
    var q = G.filter(function (g) { return g.tmo === 3 && g.latest; }).sort(function (a, b) { return a.tend < b.tend ? -1 : 1; });
    if (q.length) {
      var judged = q.filter(function (g) { return g.actual !== null; });
      var ab = judged.filter(function (g) { return g.outcome === "Above range"; }).length;
      p.appendChild(el("h4", { cls: "rc-h", text: judged.length ? gMetric + ": above the guided range in " + ab + " of " + judged.length + " quarters" : gMetric + " guidance by quarter" }));
      var c1 = rangeChart(q.map(function (g) { return { x: g.target, lo: g.lo, hi: g.hi, act: g.actual }; }), gMetric + " guidance against results");
      if (c1) p.appendChild(c1);
      p.appendChild(el("p", { cls: "rc-legend" }, el("span", null, el("i", { cls: "rc-sw rc-band" }), "Range guided a quarter earlier"),
        el("span", null, el("i", { cls: "rc-sw rc-act" }), "Reported result")));
    }
    // the newest full year outlook and how it moved
    var fy = G.filter(function (g) { return g.tmo === 12; });
    if (fy.length) {
      var tgt = fy.map(function (g) { return g.tend; }).sort().pop();
      var seq = fy.filter(function (g) { return g.tend === tgt; }).sort(function (a, b) { return a.filed < b.filed ? -1 : 1; });
      var raised = seq.filter(function (g) { return g.status === "Raised"; }).length, cut = seq.filter(function (g) { return g.status === "Lowered"; }).length;
      p.appendChild(el("h4", { cls: "rc-h", text: seq[0].target + " outlook" + (seq.length > 1 ? ": raised at " + raised + " of " + (seq.length - 1) + " updates" + (cut ? ", lowered at " + cut : "") : "") }));
      var c2 = rangeChart(seq.map(function (g) { return { x: shortDate(g.filed), lo: g.lo, hi: g.hi, act: seq[seq.length - 1] === g && g.actual !== null ? g.actual : null }; }), seq[0].target + " outlook by date given", true);
      if (c2) p.appendChild(c2);
      p.appendChild(el("p", { cls: "rc-note", text: "Each bar is the range given on that date; the line joins the midpoints." }));
    }
    // every statement
    p.appendChild(el("h4", { cls: "rc-h", text: "Every guidance statement" }));
    var body = el("tbody");
    G.slice().sort(function (a, b) { return a.filed < b.filed ? 1 : a.filed > b.filed ? -1 : 0; }).forEach(function (g) {
      body.appendChild(el("tr", null,
        el("td", { text: g.target }), el("td", { cls: "num", text: g.filed }),
        el("td", { cls: "num" }, el("button", { type: "button", cls: "rc-num", title: "Show the sentence", on: { click: function () { showPassage(g.pid, g.quote, g.doc); } } },
          g.lo === g.hi ? fmt(g.lo, "USD") : fmt(g.lo, "USD") + " to " + fmt(g.hi, "USD"))),
        el("td", { text: g.status }),
        el("td", { cls: "num" }, g.actual !== null ? el("button", { type: "button", cls: "rc-num", on: { click: function () { showFigure(g.afig); } } }, fmt(g.actual, "USD")) : "\u2013"),
        el("td", { cls: "num", text: g.latest && g.vs_mid !== null && g.vs_mid !== undefined ? pct(g.vs_mid) : "" }),
        el("td", { cls: "rc-out-" + g.outcome.split(" ")[0].toLowerCase(), text: g.latest ? g.outcome : g.outcome === "Pending" ? "Pending" : "Superseded" })));
    });
    p.appendChild(el("div", { cls: "table-wrap rc-table" }, el("table", null,
      el("thead", null, el("tr", null, ["For", "Guided on", "Range", "Change", "Actual", "vs midpoint", "Outcome"].map(function (h, i) {
        return el("th", { cls: i === 1 || i === 2 || i === 4 || i === 5 ? "num" : null, text: h });
      }))), body)));
    p.appendChild(el("p", { cls: "rc-note", text: "Each guide is compared with the previous one for the same period, and the newest one with the result reported later." }));
  }
  function shortDate(d) {
    var M = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
    return M[+d.slice(5, 7) - 1] + " " + d.slice(2, 4);
  }

  /* ---------- Commentary check ---------- */
  var VERDICT_CLS = { "Contradicted": "bad", "Differs from filing": "bad", "Mixed": "warn", "Definition differs": "warn",
                      "Supported": "good", "Matches filing": "good", "Not checkable": "" };
  function claims(p) {
    var counts = {};
    D.claims.forEach(function (c) { counts[c.verdict] = (counts[c.verdict] || 0) + 1; });
    var present = VERDICTS.filter(function (v) { return counts[v]; });
    if (!verdicts) { verdicts = FLAG.filter(function (v) { return counts[v]; }); if (!verdicts.length) verdicts = present.slice(); }
    p.appendChild(el("p", { cls: "rc-lead", text: D.claims.length ? D.claims.length + " statements management made about its results, each tested against the reported figures." : "No checkable statements in these documents." }));
    var bar = el("div", { cls: "rc-chips", role: "group", "aria-label": "Filter by verdict" });
    present.forEach(function (v) {
      bar.appendChild(chip(v + " " + counts[v], verdicts.indexOf(v) >= 0, function () {
        var i = verdicts.indexOf(v); if (i >= 0) verdicts.splice(i, 1); else verdicts.push(v); render();
      }, "rc-v-" + (VERDICT_CLS[v] || "none")));
    });
    if (present.length) p.appendChild(bar);
    p.appendChild(testBox());
    var list = D.claims.filter(function (c) { return verdicts.indexOf(c.verdict) >= 0; })
      .sort(function (a, b) { return VERDICTS.indexOf(a.verdict) - VERDICTS.indexOf(b.verdict) || (a.filed < b.filed ? 1 : -1); });
    if (!list.length && D.claims.length) p.appendChild(el("p", { cls: "rc-note", text: "Pick a verdict above to list its statements." }));
    list.forEach(function (c) {
      p.appendChild(el("article", { cls: "rc-claim" },
        el("p", { cls: "rc-claim-top" }, el("span", { cls: "rc-verdict " + (VERDICT_CLS[c.verdict] || ""), text: c.verdict }), " " + c.metric + " \u00b7 " + c.doc),
        el("blockquote", { text: "\u201c" + c.quote.replace(/^[\u201c"]+|[\u201d"]+$/g, "") + "\u201d" }),
        el("p", { cls: "rc-why", text: c.why }),
        evList(c.ev),
        el("p", null, srcBtn("Show in the filing", function () { showPassage(c.pid, c.quote, c.doc); }),
          c.def ? srcBtn("Company's definition", function () { showPassage(c.def, null, "Definition"); }) : null)));
    });
  }
  function evList(evs) {
    if (!evs || !evs.length) return null;
    return el("ul", { cls: "rc-ev" }, evs.map(function (e) {
      return el("li", null, e.label + ", " + e.p + ": ",
        e.ids && e.ids.length && D.figures[e.ids[0]] ? el("button", { type: "button", cls: "rc-num", on: { click: function () { showFigure(e.ids[0]); } } }, fmt(e.v, e.u)) : fmt(e.v, e.u),
        e.cp && e.cv !== null && e.cv !== undefined ? " vs " + e.cp + ": " + fmt(e.cv, e.u) : "");
    }));
  }
  /* Test a statement: the same checker, on a sentence the visitor types. Needs the live function. */
  function testBox() {
    var quarters = Array.from(new Set(D.metrics.filter(function (m) { return m.mo === 3 && m.k === "revenue"; }).map(function (m) { return m.end; }))).sort().reverse();
    var box = el("form", { cls: "rc-test", novalidate: "" });
    if (!quarters.length) return el("span");
    var inp = el("input", { type: "text", id: "rc-test-s", maxlength: "400", autocomplete: "off", placeholder: "e.g. Operating margin improved compared to last quarter" });
    inp.value = testText;
    var sel = el("select", { id: "rc-test-q", "aria-label": "Quarter" }, quarters.map(function (e) {
      var m = D.metrics.filter(function (x) { return x.end === e && x.mo === 3; })[0];
      return el("option", { value: e, text: m ? m.p : e });
    }));
    var res = el("div", { cls: "rc-test-out", "aria-live": "polite" });
    box.appendChild(el("h4", { cls: "rc-h", text: "Test a statement" }));
    box.appendChild(el("p", { cls: "rc-note rc-tight", text: "Type something management said, pick the quarter, and the checker tests it the same way it tests the filings. Useful on a live earnings call." }));
    box.appendChild(el("label", { "for": "rc-test-s", cls: "sr-only", text: "Statement" }));
    box.appendChild(el("div", { cls: "fx-row rc-test-row" }, inp, sel, el("button", { type: "submit", cls: "btn primary", text: "Check" })));
    box.appendChild(res);
    box.addEventListener("submit", function (e) {
      e.preventDefault();
      testText = inp.value;
      if (!inp.value.trim()) { res.textContent = "Type a sentence first."; return; }
      res.textContent = "Checking\u2026";
      fetch("/api/research", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ statement: inp.value, period: sel.value, fy: D.fy, metrics: D.metrics }) })
        .then(function (r) { return r.json().catch(function () { return { error: "The check did not answer." }; }); })
        .then(function (j) {
          res.textContent = "";
          if (j.error) { res.appendChild(el("p", { cls: "rc-bad", text: j.error })); return; }
          if (!j.results.length) { res.appendChild(el("p", { cls: "rc-note", text: j.note })); return; }
          j.results.forEach(function (c) {
            res.appendChild(el("div", { cls: "rc-claim" },
              el("p", { cls: "rc-claim-top" }, el("span", { cls: "rc-verdict " + (VERDICT_CLS[c.verdict] || ""), text: c.verdict }), " " + c.metric),
              el("p", { cls: "rc-why", text: c.why }), evList(c.ev)));
          });
          track("copilot_test", { verdict: j.results[0].verdict });
        })
        .catch(function () { res.textContent = "The checker could not be reached. It runs on the live site only."; });
    });
    return box;
  }

  /* ---------- Risks ---------- */
  function risks(p) {
    var R = D.risks, n = R.counts || {};
    if (R.all.length) p.appendChild(el("p", { cls: "rc-lead", text: (n.Unchanged || 0) + " of " + R.all.length + " risk factors in the latest annual report are unchanged from the year before." }));
    if (R.changes.length) {
      p.appendChild(el("h4", { cls: "rc-h", text: "What changed" }));
      R.changes.forEach(function (r) {
        p.appendChild(el("article", { cls: "rc-claim" },
          el("p", { cls: "rc-claim-top" }, el("span", { cls: "rc-verdict " + (r.status === "New" || r.status === "Added in quarterly update" ? "warn" : ""), text: r.status }), " " + r.cat + " \u00b7 " + r.doc),
          r.prev ? el("p", { cls: "rc-why" }, el("s", { text: r.prev })) : null,
          el("p", { text: r.h })));
      });
    }
    if (R.headwinds.length) {
      var cats = {};
      R.headwinds.forEach(function (r) { cats[r.cat] = (cats[r.cat] || 0) + 1; });
      var order = Object.keys(cats).sort(function (a, b) { return cats[b] - cats[a]; }), max = cats[order[0]];
      p.appendChild(el("h4", { cls: "rc-h", text: "Headwinds management raised itself" }));
      p.appendChild(el("div", { cls: "rc-bars", role: "list" }, order.map(function (c) {
        return el("div", { cls: "rc-bar", role: "listitem" }, el("span", { cls: "rc-bar-l", text: c }),
          el("span", { cls: "rc-bar-t" }, el("i", { style: "width:" + Math.max(4, cats[c] / max * 100) + "%" })), el("span", { cls: "num", text: String(cats[c]) }));
      })));
      p.appendChild(el("ul", { cls: "rc-insights rc-gap" }, R.headwinds.slice(-12).reverse().map(function (r) {
        return el("li", null, el("strong", { text: r.cat + ": " }), r.h + " ",
          srcBtn("Source", function () { showPassage(r.pid, r.h, r.doc); }));
      })));
    }
    if (R.all.length) {
      var more = el("details", { cls: "rc-more rc-gap" }, el("summary", { text: "Search all " + R.all.length + " risk factors in the latest annual report" }));
      if (riskQ) more.open = true;
      p.appendChild(more);
      p = more;
      var q = el("input", { type: "search", id: "rc-risk-q", placeholder: "Search, e.g. AI, interest, supplier", autocomplete: "off" });
      q.value = riskQ;
      var list = el("div");
      var draw = function () {
        list.textContent = "";
        var t = riskQ.toLowerCase(), hits = R.all.filter(function (r) { return !t || (r.heading + " " + r.category).toLowerCase().indexOf(t) >= 0; });
        list.appendChild(el("p", { cls: "rc-note rc-tight", text: hits.length + " of " + R.all.length }));
        var last = null, ul = null;
        hits.forEach(function (r) {
          if (r.category !== last) { last = r.category; list.appendChild(el("p", { cls: "rc-cat", text: r.category })); ul = el("ul", { cls: "rc-rlist" }); list.appendChild(ul); }
          ul.appendChild(el("li", null, r.status !== "Unchanged" ? el("span", { cls: "rc-verdict warn", text: r.status }) : null, r.status !== "Unchanged" ? " " : "", hl(r.heading, riskQ)));
        });
      };
      q.addEventListener("input", function () { riskQ = q.value; draw(); });
      p.appendChild(el("p", { cls: "rc-pick" }, el("label", { "for": "rc-risk-q", cls: "sr-only", text: "Search risk factors" }), q));
      p.appendChild(list);
      draw();
    }
    if (!R.changes.length && !R.headwinds.length && !R.all.length) p.appendChild(el("p", { cls: "rc-note", text: "No risk factor section in these documents." }));
  }
  function hl(text, q) {
    var s = el("span");
    var i = q ? text.toLowerCase().indexOf(q.toLowerCase()) : -1;
    if (i < 0) { s.textContent = text; return s; }
    s.appendChild(document.createTextNode(text.slice(0, i)));
    s.appendChild(el("mark", { text: text.substr(i, q.length) }));
    s.appendChild(document.createTextNode(text.slice(i + q.length)));
    return s;
  }

  /* ---------- Documents: open a filing and search inside it ---------- */
  function documents(p) {
    if (!docSel || !D.docs.some(function (d) { return d.id === docSel; })) docSel = D.docs[D.docs.length - 1].id;
    var sel = el("select", { id: "rc-doc", on: { change: function () { docSel = +sel.value; render(); } } },
      D.docs.slice().reverse().map(function (d) { var o = el("option", { value: String(d.id), text: (d.filed ? d.filed + " \u00b7 " : "") + d.t }); if (d.id === docSel) o.selected = true; return o; }));
    var q = el("input", { type: "search", id: "rc-doc-q", placeholder: "Find in this document", autocomplete: "off" });
    q.value = docQ;
    var d = D.docs.filter(function (x) { return x.id === docSel; })[0];
    p.appendChild(el("div", { cls: "rc-docbar" }, el("label", { "for": "rc-doc", cls: "sr-only", text: "Document" }), sel,
      el("label", { "for": "rc-doc-q", cls: "sr-only", text: "Find in this document" }), q));
    p.appendChild(el("p", { cls: "rc-note rc-tight" }, d && d.url && /^https:\/\/www\.sec\.gov\//.test(d.url) ? el("a", { href: d.url, rel: "noopener", target: "_blank", text: "Open the original on SEC EDGAR" }) : "Your upload, held in memory only"));
    var list = el("div", { cls: "rc-doclist" });
    p.appendChild(list);
    var LIMIT = 80;
    var draw = function () {
      list.textContent = "";
      var all = (DOCS.data.passages || {})[docSel] || [];
      var t = docQ.trim().toLowerCase();
      var hits = all.filter(function (x) {
        if (!t) return true;
        return x.t ? x.t.toLowerCase().indexOf(t) >= 0 : x.rows.some(function (r) { return r.join(" ").toLowerCase().indexOf(t) >= 0; });
      });
      list.appendChild(el("p", { cls: "rc-note rc-tight", text: t ? hits.length + " passages mention \u201c" + docQ.trim() + "\u201d" + (hits.length > LIMIT ? ", first " + LIMIT + " shown" : "") :
        all.length + " passages" + (all.length > LIMIT ? ", first " + LIMIT + " shown: search to find the rest" : "") + ((DOCS.data.cut || []).indexOf(docSel) >= 0 ? ". Long document: the end is not included here" : "") }));
      var page = el("div", { cls: "rc-docpage" }), lastHead = null;
      hits.slice(0, LIMIT).forEach(function (x) {
        var head = [x.s, x.pg ? "page " + x.pg : ""].filter(Boolean).join(" \u00b7 ");
        if (head && (head !== lastHead || t)) page.appendChild(el("p", { cls: "rc-srcdoc", text: head }));
        lastHead = head;
        if (x.rows) page.appendChild(el("div", { cls: "table-wrap rc-srctable" }, el("table", null, x.rows.map(function (r) {
          return el("tr", null, r.map(function (c, j) { return el("td", { cls: j > 0 ? "num" : "" }, t ? hl(c, docQ.trim()) : c); }));
        }))));
        else page.appendChild(el("p", { cls: t ? "rc-hitp" : null }, t ? hl(snip(x.t, t), docQ.trim()) : x.t));
      });
      list.appendChild(page);
    };
    q.addEventListener("input", function () { docQ = q.value; clearTimeout(q._t); q._t = setTimeout(draw, 150); });
    var key = D.upload ? "upload" : D.ticker;
    if (DOCS.key === key && DOCS.data) return draw();
    if (D.upload && D.docs_full) { DOCS = { key: key, data: D.docs_full }; return draw(); }
    list.appendChild(el("p", { cls: "rc-note", text: "Loading the full text of the filings\u2026" }));
    var url = D.ticker === "TOST" ? "projects/research-copilot/web/toast-docs.json" : "/api/research?ticker=" + encodeURIComponent(D.ticker) + "&part=docs";
    fetch(url).then(function (r) { return r.json(); }).then(function (j) {
      if (j.error) throw new Error(j.error);
      DOCS = { key: key, data: j };
      if (tab === "docs" && (D.upload ? "upload" : D.ticker) === key) draw();
    }).catch(function (e) { list.textContent = ""; list.appendChild(el("p", { cls: "rc-bad", text: (e && e.message) || "The full text could not be loaded. The links above open each filing on SEC EDGAR." })); });
  }
  function snip(text, t) {
    if (text.length < 700) return text;
    var i = text.toLowerCase().indexOf(t);
    var a = Math.max(0, i - 280), b = Math.min(text.length, i + t.length + 380);
    return (a > 0 ? "\u2026" : "") + text.slice(a, b) + (b < text.length ? "\u2026" : "");
  }

  /* ---------- Report ---------- */
  function report(p) {
    var name = (D.ticker || "research").toLowerCase() + "-research-draft";
    var url = URL.createObjectURL(new Blob([D.report], { type: "text/html" }));
    var row = el("p", { cls: "rc-dl" }, el("a", { cls: "btn", href: url, download: name + ".html", text: "Download the report (HTML)" }));
    if (D.report_md) row.appendChild(el("a", { cls: "btn", href: URL.createObjectURL(new Blob([D.report_md], { type: "text/markdown" })), download: name + ".md", text: "Markdown" }));
    p.appendChild(row);
    var f = el("iframe", { cls: "rc-report", title: "Draft research report", sandbox: "", loading: "lazy" });
    f.srcdoc = D.report;
    p.appendChild(f);
  }

  /* ---------- source viewer ---------- */
  function docOf(pid) { var ps = D.passages[pid]; return ps && D.docs.filter(function (d) { return d.id === ps.d; })[0]; }
  function showMetric(m) {
    if (m.ids.length === 1 || m.how === "reported") return showFigure(m.ids[0], m.how === "reported" && m.agree > 1 ? m.agree + " documents agree on this number." : null);
    openDlg(D.labels[m.k] + ", " + m.p + ": " + fmt(m.v, m.u), "Computed: " + m.f + ". The inputs:", m.ids.slice(0, 4).map(function (id) { return figureBlock(id); }));
  }
  function showFigure(id, note) {
    var f = D.figures[id];
    if (!f) return;
    openDlg(f.l + ", " + f.p + ": " + f.v, note || "Read by " + f.how + ".", [figureBlock(id)]);
  }
  function figureBlock(id) {
    var f = D.figures[id], ps = f && D.passages[f.pid], d = f && docOf(f.pid);
    var box = el("div", { cls: "rc-srcbox" });
    if (!f) return box;
    box.appendChild(el("p", { cls: "rc-srcdoc" }, el("strong", { text: f.l + ", " + f.p + " = " + f.v }), " \u00b7 ",
      d ? docLink(d) : "", ps && ps.s ? " \u00b7 " + ps.s : "", ps && ps.pg ? " \u00b7 page " + ps.pg : ""));
    if (ps && ps.rows) box.appendChild(tableView(ps.rows, f.cell));
    else if (ps && ps.t) box.appendChild(el("p", { cls: "rc-srctext", text: ps.t }));
    return box;
  }
  function showPassage(pid, quote, docTitle) {
    var ps = D.passages[pid], d = docOf(pid);
    var box = el("div", { cls: "rc-srcbox" });
    box.appendChild(el("p", { cls: "rc-srcdoc" }, d ? docLink(d) : docTitle || "", ps && ps.s ? " \u00b7 " + ps.s : "", ps && ps.pg ? " \u00b7 page " + ps.pg : ""));
    if (ps && ps.rows) box.appendChild(tableView(ps.rows, null));
    else if (ps && ps.t) box.appendChild(markText(ps.t, quote));
    openDlg(quote ? "The sentence in the filing" : "In the filing", null, [box]);
  }
  function docLink(d) {
    return d.url && /^https:\/\/www\.sec\.gov\//.test(d.url) ? el("a", { href: d.url, rel: "noopener", target: "_blank", text: d.t }) : el("span", { text: d.t });
  }
  function tableView(rows, cell) {
    var t = el("table");
    rows.forEach(function (r, i) {
      var hit = cell && cell[0] === i;
      t.appendChild(el("tr", { cls: hit ? "rc-hitrow" : null }, r.map(function (c, j) {
        return el("td", { cls: (j > 0 ? "num" : "") + (hit && cell[1] === j ? " rc-hit" : ""), text: c });
      })));
    });
    var w = el("div", { cls: "table-wrap rc-srctable" }, t);
    setTimeout(function () { var h = w.querySelector(".rc-hit"); if (h) h.scrollIntoView({ block: "center", inline: "center" }); }, 30);
    return w;
  }
  function markText(text, quote) {
    var p = el("p", { cls: "rc-srctext" });
    var i = quote ? text.indexOf(quote) : -1;
    if (i < 0 && quote) { var q = quote.slice(0, 60); i = text.indexOf(q); if (i >= 0) quote = text.substr(i, quote.length); }
    if (i < 0) { p.textContent = text; return p; }
    p.appendChild(document.createTextNode(text.slice(0, i)));
    p.appendChild(el("mark", { text: text.substr(i, quote.length) }));
    p.appendChild(document.createTextNode(text.slice(i + quote.length)));
    setTimeout(function () { var m = p.querySelector("mark"); if (m) m.scrollIntoView({ block: "center" }); }, 30);
    return p;
  }
  function openDlg(title, sub, blocks) {
    var body = $("rc-source-body");
    body.textContent = "";
    $("rc-source-title").textContent = title;
    if (sub) body.appendChild(el("p", { cls: "rc-note", text: sub }));
    blocks.forEach(function (b) { body.appendChild(b); });
    if (dlg.showModal) { if (!dlg.open) dlg.showModal(); } else dlg.setAttribute("open", "");
    track("copilot_source", {});
  }
  $("rc-source-close").addEventListener("click", function () { dlg.close ? dlg.close() : dlg.removeAttribute("open"); });
  dlg.addEventListener("click", function (e) { if (e.target === dlg) dlg.close(); });

  /* Toast loads when the app scrolls near view, so the page itself stays light. */
  var started = false;
  function start() { if (!started) { started = true; runTicker("TOST"); } }
  if ("IntersectionObserver" in window) {
    var io = new IntersectionObserver(function (es) { if (es.some(function (e) { return e.isIntersecting; })) { io.disconnect(); start(); } }, { rootMargin: "400px" });
    io.observe(root);
  } else start();
})();
