-- Rasaif — D1 schema. Full-text search via FTS5 over analysed columns.
DROP TABLE IF EXISTS fts;
DROP TABLE IF EXISTS pairs;
DROP TABLE IF EXISTS words;
DROP TABLE IF EXISTS books;
DROP TABLE IF EXISTS hits;
-- dir: 'ar' = Arabic original translated into a European language; 'xx' = European original translated into Arabic
-- lang: language of the non-Arabic side (en, fr, de …)
CREATE TABLE books (source TEXT PRIMARY KEY, n INTEGER NOT NULL, dir TEXT NOT NULL DEFAULT 'ar', lang TEXT NOT NULL DEFAULT 'en');
CREATE TABLE pairs (
  id INTEGER PRIMARY KEY,
  source TEXT NOT NULL, seq INTEGER NOT NULL,
  ar TEXT, en TEXT,
  ar_norm TEXT, ar_lex TEXT, ar_root TEXT,   -- one token per word of `ar`
  en_norm TEXT, en_stem TEXT                 -- one token per word of `en`
);
CREATE UNIQUE INDEX pairs_src_seq ON pairs(source, seq);
CREATE VIRTUAL TABLE fts USING fts5(
  ar_norm, ar_lex, ar_root, en_norm, en_stem,
  content='pairs', content_rowid='id', tokenize='unicode61 remove_diacritics 0'
);
CREATE TABLE words (form TEXT PRIMARY KEY, lex TEXT, root TEXT) WITHOUT ROWID;

-- searches per visitor per hour (key = ip|hour)
CREATE TABLE hits (k TEXT PRIMARY KEY, n INTEGER NOT NULL) WITHOUT ROWID;
