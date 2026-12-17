// Rasaif — the word analyses of newly added books, for the first database (which answers every search's analysis).
// Usage: node words_sql.mjs <words.json> <out_dir> [<more words.json> …]
import fs from 'fs'; import path from 'path';
const [,, first, outDir, ...more] = process.argv;
const q = s => "'" + String(s ?? '').replace(/'/g, "''") + "'";
const words = Object.assign({}, ...[first, ...more].map(f => JSON.parse(fs.readFileSync(f, 'utf8'))));
fs.mkdirSync(outDir, { recursive: true });
let buf = '', rows = [], n = 0;
const flush = () => { if (rows.length) { buf += 'INSERT OR IGNORE INTO words (form,lex,root) VALUES\n' + rows.join(',\n') + ';\n'; rows = []; } };
for (const [f, [l, r]] of Object.entries(words)) {
  rows.push(`(${q(f)},${q(l)},${q(r)})`);
  if (rows.length >= 800) flush();
  if (buf.length > 900_000) { fs.writeFileSync(path.join(outDir, `w${String(++n).padStart(3, '0')}.sql`), buf); buf = ''; }
}
flush(); if (buf) fs.writeFileSync(path.join(outDir, `w${String(++n).padStart(3, '0')}.sql`), buf);
console.log(Object.keys(words).length, 'forms in', n, 'files');
