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
  var D = null, tab = "overview", freq = 3, verdictFilter = "flagged";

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
      D = j; tab = "overview";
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
  var TABS = [["overview", "Overview"], ["numbers", "Numbers"], ["guidance", "Guidance"], ["claims", "Commentary check"],
              ["risks", "Risks"], ["sources", "Sources"], ["report", "Report"]];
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
      bar.appendChild(el("button", { type: "button", role: "tab", cls: "rc-tab", id: "rc-tab-" + t[0], "aria-selected": String(tab === t[0]),
        "aria-controls": "rc-panel", on: { click: function () { tab = t[0]; render(); track("copilot_tab", { tab: t[0] }); } } },
        t[1], t[0] === "claims" && c.flagged ? el("span", { cls: "rc-count", text: String(c.flagged) }) : null));
    });
    out.appendChild(bar);
    var panel = el("div", { id: "rc-panel", role: "tabpanel", "aria-labelledby": "rc-tab-" + tab, cls: "rc-panel" });
    ({ overview: overview, numbers: numbers, guidance: guidance, claims: claims, risks: risks, sources: sources, report: report })[tab](panel);
    out.appendChild(panel);
  }

  function srcBtn(label, fn) {
    return el("button", { type: "button", cls: "rc-src", on: { click: fn } }, label);
  }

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
    p.appendChild(el("h4", { cls: "rc-h", text: "What to look at first" }));
    p.appendChild(el("ul", { cls: "rc-insights" }, D.insights.map(function (i) {
      return el("li", null, el("strong", { text: i[0] }), " " + i[1]);
    })));
    p.appendChild(el("p", { cls: "rc-note", text: "Read by code from the filings: XBRL tags first, then the tables, checked against each other. Not investment advice." }));
  }

  function numbers(p) {
    var seg = el("div", { cls: "rc-seg", role: "group", "aria-label": "Period" });
    [[3, "Quarterly"], [12, "Annual"]].forEach(function (o) {
      seg.appendChild(el("button", { type: "button", "aria-pressed": String(freq === o[0]), on: { click: function () { freq = o[0]; render(); } } }, o[1]));
    });
    p.appendChild(seg);
    var rows = D.metrics.filter(function (m) { return m.mo === freq; });
    var ends = Array.from(new Set(rows.filter(function (m) { return m.k === "revenue"; }).map(function (m) { return m.end; }))).sort();
    if (!ends.length) ends = Array.from(new Set(rows.map(function (m) { return m.end; }))).sort();
    ends = ends.slice(freq === 3 ? -6 : -4);
    if (!ends.length) { p.appendChild(el("p", { cls: "rc-note", text: "No " + (freq === 3 ? "quarterly" : "annual") + " figures in these documents." })); return; }
    var by = {};
    rows.forEach(function (m) { by[m.k + "|" + m.end] = m; });
    var head = el("tr", null, el("th", { text: "Metric" }), ends.map(function (e) {
      var any = rows.filter(function (m) { return m.end === e; })[0];
      return el("th", { cls: "num", text: any ? any.p : e });
    }));
    var body = el("tbody");
    D.table.forEach(function (k) {
      if (!ends.some(function (e) { return by[k + "|" + e]; })) return;
      body.appendChild(el("tr", null, el("td", { text: D.labels[k] || k }), ends.map(function (e) {
        var m = by[k + "|" + e];
        if (!m) return el("td", { cls: "num rc-na", text: "\u2013" });
        return el("td", { cls: "num" + (m.v < 0 ? " neg" : "") }, el("button", { type: "button", cls: "rc-num rc-" + m.how,
          title: m.how === "computed" ? "Computed: " + m.f : m.how === "derived" ? "Derived: " + m.f : "Reported in the filings",
          on: { click: function () { showMetric(m); } } }, fmt(m.v, m.u)));
      })));
    });
    p.appendChild(el("div", { cls: "table-wrap rc-table" }, el("table", null, el("thead", null, head), body)));
    p.appendChild(el("p", { cls: "rc-note" }, "Click any number to see where it came from. ",
      el("span", { cls: "rc-key rc-computed", text: "Underlined" }), " numbers are computed from reported lines (margins, free cash flow, Q4 as full year less nine months)."));
  }

  function guidance(p) {
    var latest = D.guidance.filter(function (g) { return g.latest && g.outcome !== "Pending"; });
    if (latest.length) {
      var above = latest.filter(function (g) { return g.outcome === "Above range"; }).length;
      p.appendChild(el("p", { cls: "rc-lead", text: "Results landed above the guided range " + above + " of " + latest.length + " times." }));
    }
    var body = el("tbody");
    D.guidance.slice().sort(function (a, b) { return a.filed < b.filed ? 1 : a.filed > b.filed ? -1 : 0; }).forEach(function (g) {
      body.appendChild(el("tr", null,
        el("td", { text: g.short }), el("td", { text: g.target }), el("td", { cls: "num", text: g.filed }),
        el("td", { cls: "num" }, el("button", { type: "button", cls: "rc-num", title: "Show the sentence", on: { click: function () { showPassage(g.pid, g.quote, g.doc); } } },
          g.lo === g.hi ? fmt(g.lo, "USD") : fmt(g.lo, "USD") + " to " + fmt(g.hi, "USD"))),
        el("td", { text: g.status }),
        el("td", { cls: "num" }, g.actual !== null ? el("button", { type: "button", cls: "rc-num", on: { click: function () { showFigure(g.afig); } } }, fmt(g.actual, "USD")) : "\u2013"),
        el("td", { cls: "rc-out-" + g.outcome.split(" ")[0].toLowerCase(), text: g.latest ? g.outcome : g.outcome === "Pending" ? "Pending" : "Superseded" })));
    });
    p.appendChild(el("div", { cls: "table-wrap rc-table" }, el("table", null,
      el("thead", null, el("tr", null, ["Metric", "For", "Guided on", "Range", "Change", "Actual", "Outcome"].map(function (h, i) {
        return el("th", { cls: i === 2 || i === 3 || i === 5 ? "num" : null, text: h });
      }))), body)));
    p.appendChild(el("p", { cls: "rc-note", text: "Each guide is compared with the previous one for the same period, and the newest one with the result reported later." }));
  }

  var VERDICT_CLS = { "Contradicted": "bad", "Differs from filing": "bad", "Mixed": "warn", "Definition differs": "warn",
                      "Supported": "good", "Matches filing": "good", "Not checkable": "" };
  function claims(p) {
    var seg = el("div", { cls: "rc-seg", role: "group", "aria-label": "Which statements" });
    [["flagged", "Flagged (" + D.counts.flagged + ")"], ["all", "All " + D.claims.length]].forEach(function (o) {
      seg.appendChild(el("button", { type: "button", "aria-pressed": String(verdictFilter === o[0]), on: { click: function () { verdictFilter = o[0]; render(); } } }, o[1]));
    });
    p.appendChild(seg);
    var flag = ["Contradicted", "Mixed", "Differs from filing", "Definition differs"];
    var list = D.claims.filter(function (c) { return verdictFilter === "all" || flag.indexOf(c.verdict) >= 0; });
    if (!list.length) p.appendChild(el("p", { cls: "rc-lead", text: "No statement disagrees with the reported figures." }));
    list.slice().reverse().forEach(function (c) {
      var ev = c.ev.map(function (e) {
        return el("li", null, e.label + ", " + e.p + ": ",
          el("button", { type: "button", cls: "rc-num", on: { click: function () { showFigure(e.ids[0]); } } }, fmt(e.v, e.u)),
          e.cp && e.cv !== null ? " vs " + e.cp + ": " + fmt(e.cv, e.u) : "");
      });
      p.appendChild(el("article", { cls: "rc-claim" },
        el("p", { cls: "rc-claim-top" }, el("span", { cls: "rc-verdict " + (VERDICT_CLS[c.verdict] || ""), text: c.verdict }), " " + c.metric + " \u00b7 " + c.doc),
        el("blockquote", { text: "\u201c" + c.quote + "\u201d" }),
        el("p", { cls: "rc-why", text: c.why }),
        ev.length ? el("ul", { cls: "rc-ev" }, ev) : null,
        el("p", null, srcBtn("Show in the filing", function () { showPassage(c.pid, c.quote, c.doc); }),
          c.def ? srcBtn("Company's definition", function () { showPassage(c.def, null, "Definition"); }) : null)));
    });
  }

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
      p.appendChild(el("h4", { cls: "rc-h", text: "Headwinds management named" }));
      p.appendChild(el("ul", { cls: "rc-insights" }, R.headwinds.slice(-12).reverse().map(function (r) {
        return el("li", null, el("strong", { text: r.cat + ": " }), r.h + " ",
          srcBtn("Source", function () { showPassage(r.pid, r.h, r.doc); }));
      })));
    }
    if (!R.changes.length && !R.headwinds.length) p.appendChild(el("p", { cls: "rc-note", text: "No risk factor section in these documents." }));
  }

  function sources(p) {
    p.appendChild(el("ul", { cls: "rc-docs" }, D.docs.slice().reverse().map(function (d) {
      return el("li", null, el("span", { cls: "num", text: d.filed || "" }), " ",
        d.url && /^https:\/\/www\.sec\.gov\//.test(d.url) ? el("a", { href: d.url, rel: "noopener", target: "_blank", text: d.t }) : el("span", { text: d.t }));
    })));
    p.appendChild(el("p", { cls: "rc-note", text: "Public filings from SEC EDGAR, fetched live; each link opens the original document." }));
  }

  function report(p) {
    var blob = new Blob([D.report], { type: "text/html" });
    var url = URL.createObjectURL(blob);
    var name = (D.ticker || "research").toLowerCase() + "-research-draft.html";
    p.appendChild(el("p", null, el("a", { cls: "btn", href: url, download: name, text: "Download the draft report (HTML)" })));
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
