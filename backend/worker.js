/* =========================================================
   Rasaif Worker v6 — Cloudflare D1 (SQLite FTS5)
   GET  /books                         list of books with pair counts
   GET  /search?q=&lang=&mode=&morph=&x=&books=&dir=&page=
        dir: ar = Arabic books in European languages, xx = European books in Arabic, empty = both
        lang: both|ar|en   mode: all|any|phrase   morph: 1 = by root (Arabic) / stem (English)
        x: words to exclude   books: source names joined by "|"
   GET  /read?source=&from=&n=          consecutive pairs of one book (reader, context)
   GET  /lataif   POST /lataif   DELETE /lataif/:id   (KV, key in env.LATAIF_SECRET)
   ========================================================= */
import { enTokens, enStem } from './porter.js';

const ALLOWED = ['https://rasaif.com', 'https://www.rasaif.com', 'https://ahmedhsalghamdi.github.io'];
const PER_PAGE = 50;

/* ── Arabic normalisation: identical to analyze.py ── */
const DIAC = /[ؐ-ًؚ-ٰٟۖ-ۭـ]/g;
const NON_AR = /[^ء-غف-يٱؐ-ًؚ-ٰٟ]/g;
function arNorm(s) {
  return s.replace(DIAC, '').replace(/[أإآٱ]/g, 'ا').replace(/ى/g, 'ي').replace(/ة/g, 'ه').replace(/ؤ/g, 'و').replace(/ئ/g, 'ي');
}
const PREFIXES = ['وبال','وكال','فبال','وال','فال','بال','كال','ولل','لل','ال','و','ف','ب','ل','ك'];
const SUFFIXES = ['كما','هما','تما','ها','هم','هن','كم','كن','نا','ون','ين','ات','ان','ه','ي','ك'];
function arCandidates(w) {               // the word, then the word stripped of clitics
  const out = [w];
  for (const p of PREFIXES) if (w.startsWith(p) && w.length - p.length >= 2) { out.push(w.slice(p.length)); break; }
  for (const base of [...out]) for (const s of SUFFIXES)
    if (base.endsWith(s) && base.length - s.length >= 2) { out.push(base.slice(0, -s.length)); break; }
  return [...new Set(out)];
}

/* ── query parsing ── */
function parseQuery(raw) {
  // "quoted phrases" stay together; a trailing * means prefix
  const parts = []; const re = /"([^"]+)"|(\S+)/g; let m;
  while ((m = re.exec(raw))) parts.push(m[1] ? { phrase: m[1] } : { word: m[2] });
  return parts;
}
const isAr = s => /[؀-ۿ]/.test(s);
const ftsStr = s => '"' + s.replace(/"/g, '') + '"';

async function analyseArabic(db, words) {
  // words: normalised forms → { lex, root } using the corpus' own analysis table
  const cands = new Map(words.map(w => [w, arCandidates(w)]));
  const all = [...new Set([...cands.values()].flat())];
  const found = new Map();
  for (let i = 0; i < all.length; i += 80) {
    const chunk = all.slice(i, i + 80);
    const { results } = await db.prepare(`SELECT form, lex, root FROM words WHERE form IN (${chunk.map(() => '?').join(',')})`).bind(...chunk).all();
    for (const r of results) found.set(r.form, r);
  }
  const out = new Map();
  for (const [w, cs] of cands) {
    const hit = cs.map(c => found.get(c)).find(Boolean);
    out.set(w, hit ? { lex: hit.lex, root: hit.root } : { lex: cs[cs.length - 1], root: cs[cs.length - 1] });
  }
  return out;
}

/* Builds the FTS5 MATCH expression and the per-language "marker" sets used for highlighting */
async function buildMatch(db, { q, lang, mode, morph, x }) {
  const parts = parseQuery(q), excl = parseQuery(x || '');
  const arWords = [];
  for (const p of [...parts, ...excl]) {
    const text = p.phrase || p.word;
    for (const t of text.split(/\s+/)) if (isAr(t)) { const n = arNorm(t.replace(NON_AR, '').trim()); if (n) arWords.push(n); }
  }
  const ana = await analyseArabic(db, [...new Set(arWords)]);
  const mark = { ar: [], en: [] };          // [{col, val, prefix, phrase:[...]}]

  function termExpr(text, forcePhrase) {
    const toks = text.split(/\s+/).filter(Boolean);
    const ar = isAr(text);
    if ((lang === 'ar' && !ar) || (lang === 'en' && ar)) return null;
    if (ar) {
      const ws = toks.map(t => ({ n: arNorm(t.replace(/\*$/, '').replace(NON_AR, '')), pre: t.endsWith('*') })).filter(w => w.n);
      if (!ws.length) return null;
      if (forcePhrase || ws.length > 1 && mode === 'phrase') {
        mark.ar.push({ col: 'norm', phrase: ws.map(w => w.n) });
        return `ar_norm : ${ftsStr(ws.map(w => w.n).join(' '))}`;
      }
      return ws.map(w => {
        if (w.pre) { mark.ar.push({ col: 'norm', val: w.n, prefix: true }); return `ar_norm : ${ftsStr(w.n)}*`; }
        const a = ana.get(w.n);
        if (morph) { mark.ar.push({ col: 'root', val: a.root }); return `ar_root : ${ftsStr(a.root)}`; }
        mark.ar.push({ col: 'lex', val: a.lex }); return `ar_lex : ${ftsStr(a.lex)}`;
      }).join(mode === 'any' ? ' OR ' : ' AND ');
    }
    const ws = toks.map(t => ({ n: enTokens(t.replace(/\*$/, ''))[0], pre: t.endsWith('*') })).filter(w => w.n && w.n !== '_');
    if (!ws.length) return null;
    if (forcePhrase || ws.length > 1 && mode === 'phrase') {
      mark.en.push({ col: 'norm', phrase: ws.map(w => w.n) });
      return `en_norm : ${ftsStr(ws.map(w => w.n).join(' '))}`;
    }
    return ws.map(w => {
      if (w.pre) { mark.en.push({ col: 'norm', val: w.n, prefix: true }); return `en_norm : ${ftsStr(w.n)}*`; }
      if (morph) {   // English: Porter stem; other European languages: the word as a prefix (écrivain → écrivains)
        const s = enStem(w.n); mark.en.push({ col: 'stem', val: s });
        if (w.n.length >= 4) { mark.en.push({ col: 'norm', val: w.n, prefix: true }); return `(en_stem : ${ftsStr(s)} OR en_norm : ${ftsStr(w.n)}*)`; }
        return `en_stem : ${ftsStr(s)}`;
      }
      mark.en.push({ col: 'norm', val: w.n }); return `en_norm : ${ftsStr(w.n)}`;
    }).join(mode === 'any' ? ' OR ' : ' AND ');
  }

  let pos;
  if (mode === 'phrase') {
    // the whole query is one phrase per script
    const arText = parts.map(p => p.phrase || p.word).filter(isAr).join(' ');
    const enText = parts.map(p => p.phrase || p.word).filter(t => !isAr(t)).join(' ');
    pos = [arText && termExpr(arText, true), enText && termExpr(enText, true)].filter(Boolean);
  } else {
    pos = parts.map(p => p.phrase ? termExpr(p.phrase, true) : termExpr(p.word, false)).filter(Boolean);
  }
  if (!pos.length) return null;
  const savedMark = JSON.parse(JSON.stringify(mark));
  const neg = excl.map(p => p.phrase ? termExpr(p.phrase, true) : termExpr(p.word, false)).filter(Boolean);
  let expr = pos.map(e => `(${e})`).join(mode === 'any' ? ' OR ' : ' AND ');
  if (neg.length) expr = `(${expr}) NOT (${neg.join(' OR ')})`;
  return { expr, mark: savedMark };       // excluded words are never highlighted
}

/* marks token indices in one language of a row */
function markTokens(row, marks, l) {
  const cols = l === 'ar'
    ? { norm: (row.ar_norm || '').split(' '), lex: (row.ar_lex || '').split(' '), root: (row.ar_root || '').split(' ') }
    : { norm: (row.en_norm || '').split(' '), stem: (row.en_stem || '').split(' ') };
  const hit = new Set();
  for (const m of marks) {
    const arr = cols[m.col]; if (!arr) continue;
    if (m.phrase) {
      for (let i = 0; i + m.phrase.length <= arr.length; i++) {
        // skip '_' (punctuation-only tokens) inside the phrase, as FTS does
        let k = i, j = 0, idx = [];
        while (k < arr.length && j < m.phrase.length) { if (arr[k] === '_') { k++; continue; } if (arr[k] !== m.phrase[j]) break; idx.push(k); k++; j++; }
        if (j === m.phrase.length) idx.forEach(t => hit.add(t));
      }
    } else arr.forEach((t, i) => { if (m.prefix ? t.startsWith(m.val) : t === m.val) hit.add(i); });
  }
  return [...hit].sort((a, b) => a - b);
}

/* ── searches allowed per visitor per hour (env.SEARCH_PER_HOUR, default 100) ──
   kept in D1 so the count is exact across all of Cloudflare's machines; no KV writes,
   which is what exhausted the old worker's quota */
async function overHourly(db, env, ip, ctx) {
  const limit = parseInt(env.SEARCH_PER_HOUR || '100'), hour = Math.floor(Date.now() / 3_600_000);
  const n = await db.prepare('INSERT INTO hits (k, n) VALUES (?, 1) ON CONFLICT(k) DO UPDATE SET n = n + 1 RETURNING n').bind(`${ip}|${hour}`).first('n');
  if (Math.random() < 0.01) ctx.waitUntil(db.prepare('DELETE FROM hits WHERE k NOT LIKE ?').bind(`%|${hour}`).run());
  return n > limit ? 3600 - Math.floor((Date.now() / 1000) % 3600) : 0;
}
/* ── per-isolate burst guard ── */
const hits = new Map();
function limited(ip) {
  const now = Date.now(), w = hits.get(ip) || [];
  const recent = w.filter(t => now - t < 60_000); recent.push(now); hits.set(ip, recent);
  if (hits.size > 5000) hits.clear();
  return recent.length > 120;
}

export default {
  async fetch(request, env, ctx) {
    const origin = request.headers.get('Origin') || '';
    if (request.method === 'OPTIONS') return cors('', 204, origin);
    const url = new URL(request.url), path = url.pathname.replace(/\/+$/, '') || '/';
    try {
      if (path === '/lataif' || path.startsWith('/lataif/')) return await lataif(request, env, url, path, origin);
      if (limited(request.headers.get('CF-Connecting-IP') || '')) return cors(JSON.stringify({ error: 'rate' }), 429, origin);
      const db = env.DB;

      if (path === '/books') {
        const { results } = await db.prepare('SELECT source, n, dir, lang FROM books').all();
        return cors(JSON.stringify({ books: results }), 200, origin, 3600);
      }

      if (path === '/read') {
        const source = url.searchParams.get('source') || '';
        const from = Math.max(1, parseInt(url.searchParams.get('from') || '1') || 1);
        const n = Math.min(200, Math.max(1, parseInt(url.searchParams.get('n') || '40') || 40));
        const { results } = await db.prepare('SELECT seq, ar, en FROM pairs WHERE source = ? AND seq >= ? ORDER BY seq LIMIT ?').bind(source, from, n).all();
        const total = await db.prepare('SELECT n FROM books WHERE source = ?').bind(source).first('n');
        return cors(JSON.stringify({ source, from, total: total || 0, rows: results }), 200, origin, 86400);
      }

      if (path === '/search' || path === '/') {
        const q = (url.searchParams.get('q') || '').trim().slice(0, 300);
        // identical searches are answered from Cloudflare's cache and are not counted
        const cache = caches.default, ckey = new Request(url.toString());
        const hit = await cache.match(ckey);
        if (hit) { const r = new Response(hit.body, hit); r.headers.set('Access-Control-Allow-Origin', ALLOWED.includes(origin) ? origin : ALLOWED[0]); return r; }
        if (q) { const wait = await overHourly(db, env, request.headers.get('CF-Connecting-IP') || '', ctx);
          if (wait) return cors(JSON.stringify({ error: 'rate', retry_after: wait }), 429, origin); }
        if (!q) return cors(JSON.stringify({ found: 0, page: 1, hits: [] }), 200, origin);
        const lang = ['ar', 'en'].includes(url.searchParams.get('lang')) ? url.searchParams.get('lang') : 'both';
        const mode = ['any', 'phrase'].includes(url.searchParams.get('mode')) ? url.searchParams.get('mode') : 'all';
        const morph = url.searchParams.get('morph') === '1';
        const page = Math.min(400, Math.max(1, parseInt(url.searchParams.get('page') || '1') || 1));
        let books = (url.searchParams.get('books') || '').split('|').filter(Boolean).slice(0, 200);
        const dir = url.searchParams.get('dir');            // ar | xx | (empty = both)
        if (dir === 'ar' || dir === 'xx') {
          const { results } = await db.prepare('SELECT source FROM books WHERE dir = ?').bind(dir).all();
          const inDir = new Set(results.map(r => r.source));
          books = books.length ? books.filter(b => inDir.has(b)) : [...inDir];
          if (!books.length) return cors(JSON.stringify({ found: 0, page, hits: [] }), 200, origin);
        }
        const built = await buildMatch(db, { q, lang, mode, morph, x: url.searchParams.get('x') });
        if (!built) return cors(JSON.stringify({ found: 0, page, hits: [] }), 200, origin);

        const where = 'fts MATCH ?' + (books.length ? ` AND p.source IN (${books.map(() => '?').join(',')})` : '');
        const args = [built.expr, ...books];
        const [count, rows] = await db.batch([
          db.prepare(`SELECT count(*) AS c FROM fts JOIN pairs p ON p.id = fts.rowid WHERE ${where}`).bind(...args),
          db.prepare(`SELECT p.id, p.source, p.seq, p.ar, p.en, p.ar_norm, p.ar_lex, p.ar_root, p.en_norm, p.en_stem
                      FROM fts JOIN pairs p ON p.id = fts.rowid WHERE ${where}
                      ORDER BY bm25(fts) LIMIT ${PER_PAGE} OFFSET ${(page - 1) * PER_PAGE}`).bind(...args)
        ]);
        const hitsOut = rows.results.map(r => ({
          id: r.id, source: r.source, seq: r.seq, ar: r.ar, en: r.en,
          markAr: markTokens(r, built.mark.ar, 'ar'), markEn: markTokens(r, built.mark.en, 'en')
        }));
        const res = cors(JSON.stringify({ found: count.results[0].c, page, per_page: PER_PAGE, hits: hitsOut }), 200, origin, 300);
        ctx.waitUntil(cache.put(ckey, res.clone()));
        return res;
      }
      return cors(JSON.stringify({ error: 'not found' }), 404, origin);
    } catch (e) {
      // an error always comes back with CORS headers, so the page can show it instead of failing silently
      return cors(JSON.stringify({ error: 'server', detail: String(e && e.message || e).slice(0, 300) }), 500, origin);
    }
  }
};

async function lataif(request, env, url, path, origin) {
  if (request.method === 'GET') {
    const raw = await env.RATE_LIMIT.get('lataif_posts');
    const posts = raw ? JSON.parse(raw) : [];
    return cors(JSON.stringify({ posts: posts.filter(p => !p.draft) }), 200, origin);
  }
  const key = env.LATAIF_SECRET;
  if (!key || request.headers.get('X-Lataif-Secret') !== key) return cors(JSON.stringify({ error: 'Unauthorized' }), 401, origin);
  const raw = await env.RATE_LIMIT.get('lataif_posts');
  let posts = raw ? JSON.parse(raw) : [];
  if (request.method === 'POST') {
    const post = await request.json();
    const i = posts.findIndex(p => p.id === post.id);
    if (i >= 0) posts[i] = post; else posts.unshift(post);
  } else if (request.method === 'DELETE') {
    const id = decodeURIComponent(path.replace('/lataif/', ''));
    posts = posts.filter(p => p.id !== id);
  } else return cors('Method not allowed', 405, origin);
  await env.RATE_LIMIT.put('lataif_posts', JSON.stringify(posts));
  return cors(JSON.stringify({ ok: true }), 200, origin);
}

function cors(body, status, origin, maxAge) {
  const h = {
    'Content-Type': 'application/json; charset=utf-8',
    'Access-Control-Allow-Origin': ALLOWED.includes(origin) ? origin : ALLOWED[0],
    'Access-Control-Allow-Methods': 'GET, POST, DELETE, OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type, X-Lataif-Secret',
    'Vary': 'Origin'
  };
  if (maxAge && status === 200) h['Cache-Control'] = `public, max-age=${maxAge}`;
  return new Response(body, { status, headers: h });
}
