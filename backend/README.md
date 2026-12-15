# خادم الرصائف (Cloudflare Worker + D1)

- `worker.js` و`porter.js`: الخادم ومجذِّر الإنجليزية.
- `schema.sql`: بنية القاعدة.
- `analyze.py`: تحليل الكتب صرفيًّا (CAMeL Tools).
- `build_sql.mjs`: توليد ملفات الرفع.
- `wrangler.toml`: إعدادات النشر.

مفتاح الكتابة في اللطائف يُضبط سرًّا: `wrangler secret put LATAIF_SECRET`
وملفات الكتب لا تُرفع إلى هذا المستودع لأنه عام.
