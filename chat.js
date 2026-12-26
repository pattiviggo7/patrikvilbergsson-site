// The chat panel. main.js loads this file on the first click of the "Ask about my work" button.
// Questions go to /api/chat, which streams short progress lines and then one checked answer.
// The conversation lives in sessionStorage: it follows the visitor from page to page in this tab
// and is gone when the tab closes. Everything from the server is added as text, never as HTML.
window.pvChat = (function () {
  'use strict';
  var KEY = 'pv-chat', MAX = 400;
  var STARTERS = [
    ['background', 'What is Patrik\'s background?'],
    ['first', 'Which project should I look at first, and why?'],
    ['skills', 'Where does he use Excel, SQL and Python?'],
    ['checks', 'How are the numbers on this site checked?']
  ];
  var ERRORS = {
    offline: 'The answer did not arrive. Check your connection and try again.',
    busy: 'Something went wrong on my side. Please try again in a moment.'
  };
  // Pages that are not a project or a tool, where "this page" is not worth a suggestion.
  var PLAIN = ['index', 'about', 'recruiter', 'projects', 'tools', 'process', '404'];

  var button, panel, title, log, form, input, send, clear, abort = null;
  var state = { open: false, turns: [] };   // turns: { q, a: { text, sources, status, mode } }
  var small = window.matchMedia('(max-width: 560px)');
  var page = location.pathname.replace(/^\/|\/$|\.html$/g, '') || 'index';

  function save() { try { sessionStorage.setItem(KEY, JSON.stringify({ open: state.open, turns: state.turns.slice(-12) })); } catch (e) {} }
  function restore() {
    try {
      var s = JSON.parse(sessionStorage.getItem(KEY) || '{}');
      if (Array.isArray(s.turns)) state.turns = s.turns.filter(function (t) { return t && typeof t.q === 'string' && t.a && typeof t.a.text === 'string'; });
    } catch (e) {}
  }
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text;
    return n;
  }
  function track(name, data) { if (window.pvTrack) window.pvTrack(name, data); }

  function build() {
    panel = el('div', 'chat');
    panel.id = 'chat-panel'; panel.hidden = true;
    panel.setAttribute('role', 'dialog');
    panel.setAttribute('aria-labelledby', 'chat-title');
    var head = el('div', 'chat-head');
    title = el('h2', '', 'Ask about my work'); title.id = 'chat-title'; title.tabIndex = -1;
    clear = el('button', '', 'Clear'); clear.type = 'button'; clear.setAttribute('aria-label', 'Clear the conversation');
    var shut = el('button', '', 'Close'); shut.type = 'button'; shut.setAttribute('aria-label', 'Close the chat');
    head.appendChild(title); head.appendChild(clear); head.appendChild(shut);

    log = el('div', 'chat-log');
    log.setAttribute('role', 'log'); log.setAttribute('aria-live', 'polite'); log.tabIndex = 0;
    log.setAttribute('aria-label', 'Conversation');

    form = el('form', 'chat-form');
    var label = el('label', 'sr-only', 'Your question'); label.htmlFor = 'chat-input';
    input = el('textarea'); input.id = 'chat-input'; input.rows = 1; input.maxLength = MAX;
    input.placeholder = 'Ask a question'; input.setAttribute('enterkeyhint', 'send');
    send = el('button', 'btn primary', 'Send'); send.type = 'submit';
    form.appendChild(label); form.appendChild(input); form.appendChild(send);

    var note = el('p', 'chat-note', 'An AI assistant that answers from this site only, and can be wrong. Up to 10 questions a day. Questions are processed by Claude (Anthropic); please leave out personal details.');
    panel.appendChild(head); panel.appendChild(log); panel.appendChild(form); panel.appendChild(note);
    document.body.appendChild(panel);

    shut.addEventListener('click', close);
    clear.addEventListener('click', function () {
      if (abort) { var c = abort; abort = null; send.disabled = false; c.abort(); }
      state.turns = []; save(); render(); input.focus();
    });
    form.addEventListener('submit', function (e) { e.preventDefault(); ask(input.value); });
    input.addEventListener('input', grow);
    input.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); ask(input.value); }
    });
    panel.addEventListener('keydown', function (e) { if (e.key === 'Escape') { e.stopPropagation(); close(); } });
    log.addEventListener('click', function (e) {
      var a = e.target.closest && e.target.closest('a[href]');
      if (!a || a.protocol === 'mailto:') return;
      track('Chat source click', { page: page });
      // On a phone the panel covers the page, so step aside to show it. The chat is kept.
      if (small.matches) close();
    });
  }

  function grow() { input.style.height = 'auto'; input.style.height = Math.min(input.scrollHeight + 2, 120) + 'px'; }

  function paragraphs(host, text) {
    var list = null;
    String(text).split('\n').forEach(function (line) {
      line = line.trim();
      if (!line) { list = null; return; }
      if (line.indexOf('- ') === 0) {
        if (!list) { list = el('ul'); host.appendChild(list); }
        list.appendChild(el('li', '', line.slice(2)));
      } else { list = null; host.appendChild(el('p', '', line)); }
    });
  }

  function answerNode(a) {
    var box = el('div', 'chat-a');
    paragraphs(box, a.text);
    var ok = (a.sources || []).filter(function (s) { return s && /^(\/(?!\/)|mailto:)/.test(s.url || ''); });
    if (ok.length) {
      var ul = el('ul', 'chat-src');
      ul.setAttribute('aria-label', 'Where this comes from');
      ok.forEach(function (s) {
        var li = el('li'), link = el('a', '', s.title);
        link.href = s.url;
        li.appendChild(link);
        if (s.section) li.appendChild(el('small', '', s.section));
        ul.appendChild(li);
      });
      box.appendChild(ul);
    }
    return box;
  }

  function render() {
    log.textContent = '';
    clear.hidden = !state.turns.length;
    if (!state.turns.length) {
      log.appendChild(el('p', '', 'Ask me anything about the projects, the methods behind them or Patrik\'s background. Every answer links to the page it comes from.'));
      var box = el('div', 'chat-try');
      var list = STARTERS.slice();
      if (PLAIN.indexOf(page) < 0) list = [['page', 'What does this page show?']].concat(list.slice(0, 3));
      list.forEach(function (s) {
        var b = el('button', '', s[1]); b.type = 'button';
        b.addEventListener('click', function () { ask(s[1], s[0]); });
        box.appendChild(b);
      });
      log.appendChild(box);
      return;
    }
    state.turns.forEach(function (t) { log.appendChild(el('p', 'chat-q', t.q)); log.appendChild(answerNode(t.a)); });
    log.scrollTop = log.scrollHeight;
  }

  // Reads the newline separated JSON reply and resolves with the answer line.
  function read(res, onStatus) {
    if (!res.ok || !res.body) throw new Error('bad_response');
    var reader = res.body.getReader(), dec = new TextDecoder(), buf = '', answer = null;
    function line(l) {
      if (!l.trim()) return;
      var o = JSON.parse(l);
      if (o.type === 'status') onStatus(o.text);
      else if (o.type === 'answer') answer = o;
    }
    return reader.read().then(function step(r) {
      buf += dec.decode(r.value || new Uint8Array(), { stream: !r.done });
      var parts = buf.split('\n');
      buf = parts.pop();
      parts.forEach(line);
      if (!r.done) return reader.read().then(step);
      line(buf);
      if (!answer) throw new Error('no_answer');
      return answer;
    });
  }

  function ask(text, starter) {
    text = String(text || '').trim().slice(0, MAX);
    if (!text || abort) return;
    if (!state.turns.length) log.textContent = '';
    var ctl = abort = new AbortController();
    var timer = setTimeout(function () { ctl.abort(); }, 60000);
    send.disabled = true;
    if (!starter) { input.value = ''; grow(); }
    var mine = el('p', 'chat-q', text), wait = el('p', 'chat-wait', 'Searching the site');
    log.appendChild(mine); log.appendChild(wait);
    log.scrollTop = log.scrollHeight;
    if (starter && !small.matches) input.focus(); else if (starter) title.focus();

    var req = starter
      ? fetch('/api/chat?starter=' + starter + (starter === 'page' ? '&page=' + encodeURIComponent(page) : ''), { signal: ctl.signal })
      : fetch('/api/chat', {
        method: 'POST', signal: ctl.signal, headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: text, page: page, history: state.turns.slice(-3).map(function (t) { return { q: t.q, a: t.a.text }; }) })
      });
    req.then(function (res) { return read(res, function (s) { wait.textContent = s; }); }).then(function (a) {
      if (ctl !== abort) return;
      state.turns.push({ q: text, a: { text: a.text, sources: a.sources, status: a.status, mode: a.mode } });
      save();
      wait.remove();
      log.appendChild(answerNode(a));
      clear.hidden = false;
      // Show the start of a long answer, not its end.
      log.scrollTop = mine.offsetTop - log.offsetTop - 16;
      // Counts only: the question itself is never sent to analytics.
      track('Chat answer', { page: page, status: a.status, mode: a.mode });
    }).catch(function (e) {
      wait.remove();
      if (ctl !== abort) return;      // cleared by the visitor
      if (!log.contains(mine)) return;
      mine.remove();
      var old = log.querySelector('.chat-err'); if (old) old.remove();
      log.appendChild(el('p', 'chat-err', e && e.message === 'bad_response' ? ERRORS.busy : ERRORS.offline));
      if (!input.value) { input.value = text; grow(); }
      log.scrollTop = log.scrollHeight;
    }).then(function () {
      clearTimeout(timer);
      if (ctl === abort) { abort = null; send.disabled = false; }
    });
  }

  function open(focus) {
    if (state.open && !panel.hidden) return;
    // A conversation left open on the last page does not cover the next one on a phone.
    if (!focus && small.matches) { state.open = false; save(); return; }
    panel.hidden = false; button.hidden = true;
    button.setAttribute('aria-expanded', 'true');
    document.documentElement.classList.toggle('chat-lock', small.matches);
    state.open = true; save(); render();
    if (focus) { if (small.matches) title.focus(); else input.focus(); track('Chat opened', { page: page }); }
  }
  function close() {
    panel.hidden = true; button.hidden = false;
    button.setAttribute('aria-expanded', 'false');
    document.documentElement.classList.remove('chat-lock');
    state.open = false; save();
    button.focus({ preventScroll: true });
  }
  function init(btn) {
    button = btn;
    restore(); build();
    button.setAttribute('aria-controls', 'chat-panel');
  }
  return { init: init, open: open };
})();
