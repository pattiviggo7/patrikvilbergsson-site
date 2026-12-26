// Local preview of the explainer and the chat assistant without network access: serves the site
// and runs the API functions, the explainer's against the saved SEC fixtures. Usage: node projects/explainer/dev-server.js
// then open http://localhost:8787/explainer?t=AAPL. Set ANTHROPIC_API_KEY to try the AI read.
'use strict';
const http = require('http');
const fs = require('fs');
const path = require('path');
const { load } = require('./fixtures');

const root = path.resolve(__dirname, '../..');
const fx = load();
const edgar = require('../../api/_lib/edgar');
edgar.resolveTicker = async t => { if (!fx[t]) { const { ExplainerError } = require('../../api/_lib/metrics'); throw new ExplainerError('unknown_ticker', `${t} is not in the local fixtures (${Object.keys(fx).join(', ')}).`); } return { cik: t }; };
edgar.loadCompany = async t => fx[t];
edgar.tickerList = async () => ({ list: Object.keys(fx).map((t, i) => ({ t, n: fx[t].companyfacts.entityName, cik: i })) });
const routes = { '/api/financials': require('../../api/financials'), '/api/explain': require('../../api/explain'), '/api/search': require('../../api/search'), '/api/logo': require('../../api/logo'), '/api/news': require('../../api/news'), '/api/chat': require('../../api/chat') };
const types = { '.html': 'text/html', '.css': 'text/css', '.js': 'text/javascript', '.webp': 'image/webp', '.png': 'image/png', '.woff2': 'font/woff2', '.svg': 'image/svg+xml', '.pdf': 'application/pdf', '.json': 'application/json' };

http.createServer(async (req, res) => {
  const u = new URL(req.url, 'http://x');
  if (routes[u.pathname]) {
    req.query = Object.fromEntries(u.searchParams);
    res.status = c => { res.statusCode = c; return res; };
    res.send = b => res.end(b);
    res.json = o => { res.setHeader('content-type', 'application/json'); res.end(JSON.stringify(o)); };
    res.redirect = (c, l) => { res.statusCode = c; res.setHeader('location', l); res.end(); };
    if (req.method === 'POST') { req.body = ''; for await (const c of req) req.body += c; }
    return routes[u.pathname](req, res);
  }
  let p = path.join(root, decodeURIComponent(u.pathname));
  if (!p.startsWith(root)) { res.statusCode = 403; return res.end(); }
  if (fs.existsSync(p) && fs.statSync(p).isDirectory()) p = path.join(p, 'index.html');
  if (!fs.existsSync(p) && fs.existsSync(p + '.html')) p += '.html';
  if (!fs.existsSync(p)) { res.statusCode = 404; return res.end('not found'); }
  res.setHeader('content-type', types[path.extname(p)] || 'application/octet-stream');
  fs.createReadStream(p).pipe(res);
}).listen(process.env.PORT || 8787, () => console.log('http://localhost:' + (process.env.PORT || 8787) + '/explainer?t=AAPL'));
