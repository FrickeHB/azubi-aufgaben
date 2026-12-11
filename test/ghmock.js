// GitHub-Mock für Tests: bildet die benötigte Git-Data-API nach (Port 9099)
// /_state  -> {repo: {pfad: inhalt}}   /_reset   /_perm (POST {token: {repo: 'r'|'rw'}})   /_next422 (POST)
'use strict';
const http = require('http');
const crypto = require('crypto');

let repos, perm, next422;
function reset() {
  repos = {}; perm = {}; next422 = 0;
  for (const name of ['test/daten', 'test/status', 'test/admin']) {
    const r = {objects: {}, ref: null};
    const blob = put(r, {type: 'blob', content: '# Testdaten'});
    const tree = put(r, {type: 'tree', tree: [{path: 'README.md', mode: '100644', type: 'blob', sha: blob}]});
    r.ref = put(r, {type: 'commit', tree, parents: [], message: 'init'});
    repos[name] = r;
  }
}
function put(r, obj) {
  const sha = crypto.createHash('sha1').update(JSON.stringify(obj) + Math.random()).digest('hex');
  r.objects[sha] = obj; return sha;
}
// Baum flach als {pfad: blobSha}
function flach(r, treeSha) {
  const out = {};
  for (const e of r.objects[treeSha].tree) out[e.path] = e.sha;
  return out;
}
function zustand() {
  const s = {};
  for (const [name, r] of Object.entries(repos)) {
    s[name] = {};
    const files = flach(r, r.objects[r.ref].tree);
    for (const [p, sha] of Object.entries(files)) s[name][p] = r.objects[sha].content;
  }
  return s;
}
reset();

http.createServer((req, res) => {
  const cors = {'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*', 'Access-Control-Allow-Methods': 'GET,POST,PATCH,OPTIONS'};
  const send = (code, body) => { res.writeHead(code, {'Content-Type': 'application/json', ...cors}); res.end(JSON.stringify(body ?? {})); };
  if (req.method === 'OPTIONS') return send(204);
  let raw = '';
  req.on('data', c => raw += c);
  req.on('end', () => {
    const body = raw ? JSON.parse(raw) : null;
    const url = new URL(req.url, 'http://x');
    if (url.pathname === '/_state') return send(200, zustand());
    if (url.pathname === '/_reset') { reset(); return send(200); }
    if (url.pathname === '/_perm') { perm = body; return send(200); }
    if (url.pathname === '/_next422') { next422 = (body && body.n) || 1; return send(200); }
    const m = url.pathname.match(/^\/repos\/([^/]+\/[^/]+)\/git\/(.+)$/);
    if (!m) return send(404, {message: 'Not Found'});
    const [, name, rest] = m; const r = repos[name];
    const token = (req.headers.authorization || '').replace('Bearer ', '');
    if (!token || token === 'falsch') return send(401, {message: 'Bad credentials'});
    if (!r) return send(404, {message: 'Not Found'});
    const recht = (perm[token] || {})[name] || 'rw';
    if (recht === 'none') return send(404, {message: 'Not Found'});
    if (req.method !== 'GET' && recht !== 'rw') return send(403, {message: 'Resource not accessible'});

    if (req.method === 'GET' && rest === 'ref/heads/main') return send(200, {object: {sha: r.ref}});
    let g = rest.match(/^commits\/(\w+)$/);
    if (req.method === 'GET' && g) { const c = r.objects[g[1]]; return c ? send(200, {sha: g[1], tree: {sha: c.tree}, parents: c.parents.map(sha => ({sha}))}) : send(404); }
    g = rest.match(/^trees\/(\w+)$/);
    if (req.method === 'GET' && g) { const t = r.objects[g[1]]; return t ? send(200, {sha: g[1], tree: t.tree}) : send(404); }
    g = rest.match(/^blobs\/(\w+)$/);
    if (req.method === 'GET' && g) {
      const b = r.objects[g[1]]; if (!b) return send(404);
      return send(200, {sha: g[1], encoding: 'base64', content: Buffer.from(b.content, 'utf8').toString('base64').replace(/(.{60})/g, '$1\n')});
    }
    if (req.method === 'POST' && rest === 'blobs') {
      const content = body.encoding === 'base64' ? Buffer.from(body.content, 'base64').toString('utf8') : body.content;
      return send(201, {sha: put(r, {type: 'blob', content})});
    }
    if (req.method === 'POST' && rest === 'trees') {
      const files = body.base_tree ? flach(r, body.base_tree) : {};
      for (const e of body.tree) { if (e.sha === null) delete files[e.path]; else files[e.path] = e.sha; }
      const tree = Object.entries(files).map(([path, sha]) => ({path, mode: '100644', type: 'blob', sha}));
      return send(201, {sha: put(r, {type: 'tree', tree})});
    }
    if (req.method === 'POST' && rest === 'commits') return send(201, {sha: put(r, {type: 'commit', tree: body.tree, parents: body.parents, message: body.message})});
    if (req.method === 'PATCH' && rest === 'refs/heads/main') {
      if (next422 > 0) { next422--; return send(422, {message: 'Update is not a fast forward'}); }
      const c = r.objects[body.sha];
      if (!c || c.parents[0] !== r.ref) return send(422, {message: 'Update is not a fast forward'});
      r.ref = body.sha; return send(200, {object: {sha: r.ref}});
    }
    send(404, {message: 'Not Found'});
  });
}).listen(9099, () => console.log('ghmock auf 9099'));
