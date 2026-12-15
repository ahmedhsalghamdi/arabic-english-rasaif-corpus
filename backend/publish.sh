#!/bin/bash
# نشر خادم الرصائف وكتبه على كلاودفلير — يُشغَّل مرة واحدة من الطرفية:
#   bash ~/Documents/Rasaif/rasaif-v6/publish.sh
set -e
cd "$(dirname "$0")"
W="npx --yes wrangler@4"
DB=rasaif-v6

say(){ printf '\n\033[1;34m== %s\033[0m\n' "$1"; }

command -v npx >/dev/null || { echo "Node.js غير مثبّت. نزّله من https://nodejs.org ثم أعد تشغيل هذا الأمر."; exit 1; }

say "١) الدخول إلى كلاودفلير (تُفتح صفحة في المتصفح: اضغط Allow)"
$W whoami 2>/dev/null | grep -qi "associated with" || $W login

say "٢) قاعدة البيانات $DB"
ID=$($W d1 list --json 2>/dev/null | node -e "let s='';process.stdin.on('data',d=>s+=d).on('end',()=>{try{const a=JSON.parse(s);const d=a.find(x=>x.name==='$DB');process.stdout.write(d?d.uuid:'')}catch(e){}})")
if [ -z "$ID" ]; then
  ID=$($W d1 create $DB 2>&1 | grep -Eo '[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}' | head -1)
fi
[ -n "$ID" ] || { echo "تعذّر إنشاء القاعدة."; exit 1; }
sed -i '' "s/REPLACE_WITH_DATABASE_ID/$ID/" wrangler.toml
sed -i '' "s/database_name = \".*\"/database_name = \"$DB\"/" wrangler.toml
echo "القاعدة: $ID"

say "٣) مخزن اللطائف (KV) القديم"
KV=$($W kv namespace list 2>/dev/null | node -e "let s='';process.stdin.on('data',d=>s+=d).on('end',()=>{try{const a=JSON.parse(s.slice(s.indexOf('[')));const k=a.find(x=>/RATE_LIMIT/i.test(x.title));process.stdout.write(k?k.id:'')}catch(e){}})")
[ -n "$KV" ] || { echo "لم أجد مخزن RATE_LIMIT."; exit 1; }
sed -i '' "s/REPLACE_WITH_KV_ID/$KV/" wrangler.toml
echo "المخزن: $KV"

say "٤) رفع الكتب (قد يستغرق دقائق)"
$W d1 execute $DB --remote --yes --file=schema.sql >/dev/null
N=$(ls sql/*.sql | wc -l | tr -d ' '); i=0
for f in sql/*.sql; do
  i=$((i+1)); printf '  %s/%s  %s\n' "$i" "$N" "$(basename "$f")"
  $W d1 execute $DB --remote --yes --file="$f" >/dev/null
done

say "٥) نشر الخادم"
$W deploy

say "٦) مفتاح الكتابة في اللطائف — اكتب مفتاحًا جديدًا ثم Enter"
$W secret put LATAIF_SECRET

say "تمّ. اختبار:"
curl -s "https://rasaif-search.ahmed-hs-alghamdi.workers.dev/books" | head -c 300; echo
