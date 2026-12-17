// Rasaif — turns analyze.py output into D1 import files (sql/0001.sql …).
// Usage: node build_sql.mjs <analysis_dir> <out_dir>
import fs from 'fs'; import path from 'path'; import readline from 'readline';
import { enTokens, enStem } from './porter.js';
const [,, inDir, outDir] = process.argv;
fs.mkdirSync(outDir, { recursive: true });
const q = s => "'" + String(s ?? '').replace(/'/g, "''") + "'";
const MAX_STMT = 80_000, MAX_FILE = 1_000_000;
let fileNo = 0, buf = '', stmtRows = [], stmtLen = 0, stmtHead = '';
const files = [];
function flushFile(){ if(!buf) return; const f = path.join(outDir, String(++fileNo).padStart(4,'0') + '.sql'); fs.writeFileSync(f, buf); files.push(f); buf=''; }
function flushStmt(){ if(!stmtRows.length) return; buf += stmtHead + stmtRows.join(',\n') + ';\n'; stmtRows=[]; stmtLen=0; if (buf.length > MAX_FILE) flushFile(); }
function add(head, row){ if (head !== stmtHead || stmtLen + Buffer.byteLength(row) > MAX_STMT) { flushStmt(); stmtHead = head; } stmtRows.push(row); stmtLen += Buffer.byteLength(row); }

const START = +(process.env.START_ID || 1); const counts = {}; let id = START - 1;
// optional manifest next to the CSVs: {"Book name": {"dir": "xx", "lang": "fr"}} — default is an Arabic book in English
const manifest = fs.existsSync(path.join(inDir, 'books.json')) ? JSON.parse(fs.readFileSync(path.join(inDir, 'books.json'), 'utf8')) : {};
const info = s => ({ dir: manifest[s]?.dir === 'xx' ? 'xx' : 'ar', lang: manifest[s]?.lang || 'en' });
const rl = readline.createInterface({ input: fs.createReadStream(path.join(inDir, 'pairs.jsonl')) });
for await (const line of rl) {
  const r = JSON.parse(line); id++;
  counts[r.source] = (counts[r.source] || 0) + 1;
  const toks = enTokens(r.en);
  const en_norm = toks.join(' '), en_stem = info(r.source).lang === 'en' ? toks.map(t => t === '_' ? '_' : enStem(t)).join(' ') : en_norm;
  const vals = [id, q(r.source), r.seq, q(r.ar), q(r.en), q(r.ar_norm), q(r.ar_lex), q(r.ar_root), q(en_norm), q(en_stem)];
  add('INSERT INTO pairs (id,source,seq,ar,en,ar_norm,ar_lex,ar_root,en_norm,en_stem) VALUES\n', '(' + vals.join(',') + ')');
}
flushStmt();
for (const [s, n] of Object.entries(counts)) { const i = info(s); add('INSERT INTO books (source,n,dir,lang) VALUES\n', `(${q(s)},${n},${q(i.dir)},${q(i.lang)})`); }
const words = process.env.NO_WORDS ? {} : JSON.parse(fs.readFileSync(path.join(inDir, 'words.json'), 'utf8'));   // NO_WORDS: the analyses go to the first database only
for (const [f, [l, r]] of Object.entries(words)) add('INSERT OR IGNORE INTO words (form,lex,root) VALUES\n', `(${q(f)},${q(l)},${q(r)})`);
flushStmt(); flushFile();
// FTS index is built per range so no single statement runs too long
const step = 5000; let tail = '';
for (let a = START; a <= id; a += step)
  tail += `INSERT INTO fts(rowid,ar_norm,ar_lex,ar_root,en_norm,en_stem) SELECT id,ar_norm,ar_lex,ar_root,en_norm,en_stem FROM pairs WHERE id BETWEEN ${a} AND ${a+step-1};\n`;
fs.writeFileSync(path.join(outDir, '9999-fts.sql'), tail);
console.log(`pairs ${id}, books ${Object.keys(counts).length}, words ${Object.keys(words).length}, files ${files.length + 1}`);
