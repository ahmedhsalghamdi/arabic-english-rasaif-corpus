/* =========================================================
   Rasaif Worker v6 — Cloudflare D1 (SQLite FTS5)
   GET  /books                         list of books with pair counts
   GET  /search?q=&lang=&mode=&morph=&x=&books=&dir=&page=
        dir: ar = Arabic books in European languages, xx = European books in Arabic, empty = both
        q syntax: "exact phrase"  +required  -excluded  (any of these)  prefix*
        the answer carries facets: pair counts per book for the same query
        lang: both|ar|en   mode: all|any|phrase   morph: 1 = by root (Arabic) / stem (English)
        x: words to exclude   books: source names joined by "|"
   GET  /read?source=&from=&n=          consecutive pairs of one book (reader, context)
   GET  /lataif   POST /lataif   DELETE /lataif/:id   (KV, key in env.LATAIF_SECRET)
   The books may live in more than one D1 database (DB, DB2, …): each holds its own books, pairs and
   index; the first (DB) also holds the word analyses and the hourly counts. Search asks every one and
   merges the answers by rank, so the reader never sees where a book is kept.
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

/* ── query parsing ──
   "phrase"  exact phrase · +word required · -word excluded · (a b c) any one of them · word* prefix */
function parseQuery(raw) {
  const items = []; const re = /([+-]?)(?:"([^"]+)"|\(([^)]*)\)|(\S+))/g; let m;
  while ((m = re.exec(raw))) {
    const sign = m[1];
    if (m[2]) items.push({ kind: 'phrase', text: m[2], sign });
    else if (m[3] !== undefined) { const ws = m[3].split(/\s+/).filter(Boolean); if (ws.length) items.push({ kind: 'group', words: ws, sign }); }
    else if (m[4]) items.push({ kind: 'word', text: m[4], sign });
  }
  return items;
}
const isAr = s => /[\u0600-\u06FF]/.test(s);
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
  const items = parseQuery(q).concat(parseQuery(x || '').map(i => ({ ...i, sign: '-' })));
  const texts = items.flatMap(i => i.kind === 'group' ? i.words : [i.text]);
  const arWords = [];
  for (const text of texts) for (const t of text.split(/\s+/)) if (isAr(t)) { const n = arNorm(t.replace(NON_AR, '').trim()); if (n) arWords.push(n); }
  const ana = await analyseArabic(db, [...new Set(arWords)]);
  const mark = { ar: [], en: [] };
  let marking = true;                               // excluded words are never highlighted
  const push = (l, m) => { if (marking) mark[l].push(m); };

  function wordExpr(t) {                            // one word → FTS expression, or null
    const pre = t.endsWith('*'), ar = isAr(t);
    if ((lang === 'ar' && !ar) || (lang === 'en' && ar)) return null;
    if (ar) {
      const n = arNorm(t.replace(/\*$/, '').replace(NON_AR, '')); if (!n) return null;
      if (pre) { push('ar', { col: 'norm', val: n, prefix: true }); return `ar_norm : ${ftsStr(n)}*`; }
      const a = ana.get(n);
      if (morph) { push('ar', { col: 'root', val: a.root }); return `ar_root : ${ftsStr(a.root)}`; }
      push('ar', { col: 'lex', val: a.lex }); return `ar_lex : ${ftsStr(a.lex)}`;
    }
    const n = enTokens(t.replace(/\*$/, ''))[0]; if (!n || n === '_') return null;
    if (pre) { push('en', { col: 'norm', val: n, prefix: true }); return `en_norm : ${ftsStr(n)}*`; }
    if (morph) {   // English: Porter stem; other European languages: the word as a prefix (écrivain → écrivains)
      const s = enStem(n); push('en', { col: 'stem', val: s });
      if (n.length >= 4) { push('en', { col: 'norm', val: n, prefix: true }); return `(en_stem : ${ftsStr(s)} OR en_norm : ${ftsStr(n)}*)`; }
      return `en_stem : ${ftsStr(s)}`;
    }
    push('en', { col: 'norm', val: n }); return `en_norm : ${ftsStr(n)}`;
  }
  function phraseExpr(text) {
    const toks = text.split(/\s+/).filter(Boolean); const ar = isAr(text);
    if ((lang === 'ar' && !ar) || (lang === 'en' && ar)) return null;
    if (ar) { const ws = toks.map(t => arNorm(t.replace(NON_AR, ''))).filter(Boolean); if (!ws.length) return null;
      push('ar', { col: 'norm', phrase: ws }); return `ar_norm : ${ftsStr(ws.join(' '))}`; }
    const ws = toks.map(t => enTokens(t)[0]).filter(w => w && w !== '_'); if (!ws.length) return null;
    push('en', { col: 'norm', phrase: ws }); return `en_norm : ${ftsStr(ws.join(' '))}`;
  }
  function itemExpr(i) {
    if (i.kind === 'phrase') return phraseExpr(i.text);
    if (i.kind === 'group') { const es = i.words.map(wordExpr).filter(Boolean); return es.length ? `(${es.join(' OR ')})` : null; }
    return wordExpr(i.text);
  }

  const pos = items.filter(i => i.sign !== '-'), neg = items.filter(i => i.sign === '-');
  let posExpr = [];
  if (mode === 'phrase') {
    // the whole query (bar exclusions) is one phrase per script
    const plain = pos.flatMap(i => i.kind === 'group' ? i.words : [i.text]);
    posExpr = [phraseExpr(plain.filter(isAr).join(' ')), phraseExpr(plain.filter(t => !isAr(t)).join(' '))].filter(Boolean);
    posExpr = posExpr.length ? [posExpr.join(' AND ')] : [];
  } else {
    const req = pos.filter(i => i.sign === '+' || mode !== 'any').map(itemExpr).filter(Boolean);
    const opt = pos.filter(i => i.sign !== '+' && mode === 'any').map(itemExpr).filter(Boolean);
    // with a required word present, the optional words only colour the results, they do not narrow them
    posExpr = req.length ? req.map(e => `(${e})`) : (opt.length ? [`(${opt.join(' OR ')})`] : []);
  }
  if (!posExpr.length) return null;
  const savedMark = JSON.parse(JSON.stringify(mark));
  marking = false;
  const negExpr = neg.map(itemExpr).filter(Boolean);
  let expr = posExpr.join(' AND ');
  if (negExpr.length) expr = `(${expr}) NOT (${negExpr.join(' OR ')})`;
  return { expr, mark: savedMark };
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
      const DBS = [env.DB, env.DB2, env.DB3, env.DB4].filter(Boolean);

      if (path === '/books') {
        const all = await Promise.all(DBS.map(d => d.prepare('SELECT source, n, dir, lang FROM books').all()));
        return cors(JSON.stringify({ books: all.flatMap(r => r.results) }), 200, origin, 3600);
      }

      if (path === '/read') {
        const source = url.searchParams.get('source') || '';
        const from = Math.max(1, parseInt(url.searchParams.get('from') || '1') || 1);
        const n = Math.min(40, Math.max(1, parseInt(url.searchParams.get('n') || '20') || 20));   // a leaf at most: the book is read a page at a time, never handed over whole
        // the database that keeps this book
        const totals = await Promise.all(DBS.map(d => d.prepare('SELECT n FROM books WHERE source = ?').bind(source).first('n')));
        const k = totals.findIndex(t => t != null);
        if (k < 0) return cors(JSON.stringify({ source, from, total: 0, rows: [] }), 200, origin, 3600);
        const { results } = await DBS[k].prepare('SELECT seq, ar, en FROM pairs WHERE source = ? AND seq >= ? ORDER BY seq LIMIT ?').bind(source, from, n).all();
        return cors(JSON.stringify({ source, from, total: totals[k], rows: results }), 200, origin, 86400);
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
        const page = Math.max(1, parseInt(url.searchParams.get('page') || '1') || 1);   // every page of the results can be reached
        let books = (url.searchParams.get('books') || '').split('|').filter(Boolean).slice(0, 200);
        const dir = url.searchParams.get('dir');            // ar | xx | (empty = both)
        if (dir === 'ar' || dir === 'xx') {
          const all = await Promise.all(DBS.map(d => d.prepare('SELECT source FROM books WHERE dir = ?').bind(dir).all()));
          const inDir = new Set(all.flatMap(r => r.results).map(r => r.source));
          books = books.length ? books.filter(b => inDir.has(b)) : [...inDir];
          if (!books.length) return cors(JSON.stringify({ found: 0, page, hits: [] }), 200, origin);
        }
        const built = await buildMatch(db, { q, lang, mode, morph, x: url.searchParams.get('x') });
        if (!built) return cors(JSON.stringify({ found: 0, page, hits: [] }), 200, origin);

        const where = 'fts MATCH ?' + (books.length ? ` AND p.source IN (${books.map(() => '?').join(',')})` : '');
        const args = [built.expr, ...books];
        const COLS = 'p.id, p.source, p.seq, p.ar, p.en, p.ar_norm, p.ar_lex, p.ar_root, p.en_norm, p.en_stem';
        // pair counts per book, from every database
        const facetsBy = await Promise.all(DBS.map(d => d.prepare(`SELECT p.source AS s, count(*) AS c FROM fts JOIN pairs p ON p.id = fts.rowid WHERE ${where} GROUP BY p.source`).bind(...args).all()));
        const live = DBS.map((d, k) => k).filter(k => facetsBy[k].results.length);
        let pageRows = [];
        if (live.length === 1) {
          const d = DBS[live[0]];
          pageRows = (await d.prepare(`SELECT ${COLS} FROM fts JOIN pairs p ON p.id = fts.rowid WHERE ${where}
                      ORDER BY bm25(fts) LIMIT ${PER_PAGE} OFFSET ${(page - 1) * PER_PAGE}`).bind(...args).all()).results;
        } else if (live.length > 1) {
          // rank across databases: the best ids of each, merged by score; then the page's rows from where they live
          const need = page * PER_PAGE;
          const ranked = await Promise.all(live.map(k => DBS[k].prepare(`SELECT p.id AS id, bm25(fts) AS r FROM fts JOIN pairs p ON p.id = fts.rowid WHERE ${where} ORDER BY r LIMIT ${need}`).bind(...args).all()));
          const merged = live.flatMap((k, j) => ranked[j].results.map(x => ({ k, id: x.id, r: x.r }))).sort((a, b) => a.r - b.r).slice((page - 1) * PER_PAGE, page * PER_PAGE);
          const byK = new Map(); merged.forEach(x => byK.set(x.k, [...(byK.get(x.k) || []), x.id]));
          const got = await Promise.all([...byK].map(([k, ids]) => DBS[k].prepare(`SELECT ${COLS} FROM pairs p WHERE p.id IN (${ids.map(() => '?').join(',')})`).bind(...ids).all()));
          const rowOf = new Map(); [...byK.keys()].forEach((k, j) => got[j].results.forEach(r => rowOf.set(k + ':' + r.id, r)));
          pageRows = merged.map(x => rowOf.get(x.k + ':' + x.id)).filter(Boolean);
        }
        const rows = { results: pageRows }, facet = { results: facetsBy.flatMap(f => f.results) };
        const hitsOut = rows.results.map(r => ({
          id: r.id, source: r.source, seq: r.seq, ar: r.ar, en: r.en,
          markAr: markTokens(r, built.mark.ar, 'ar'), markEn: markTokens(r, built.mark.en, 'en')
        }));
        const facets = facet.results.map(r => ({ source: r.s, n: r.c }));
        const found = facets.reduce((a, f) => a + f.n, 0);
        const res = cors(JSON.stringify({ found, page, per_page: PER_PAGE, facets, hits: hitsOut }), 200, origin, 300);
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
