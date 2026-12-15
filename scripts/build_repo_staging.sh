#!/usr/bin/env bash
# ساخت یک کپی تمیز از پروژه برای ارسال به GitHub
# استفاده:  bash scripts/build_repo_staging.sh /tmp/ghrepo
set -euo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DST="${1:-/tmp/ghrepo}"

rm -rf "$DST"
mkdir -p "$DST"
cd "$SRC"

cp -r bot.py check_network.py doctor.py deploy_cloudflare.py deploy_github.py \
      requirements.txt .env.example README.md QUICKSTART.md DEPLOY.md \
      Dockerfile docker-compose.yml Procfile railway.json render.yaml \
      cloudflare-worker.js run_windows.bat run_linux.sh \
      hokm_bot deploy scripts "$DST"/

cd "$DST"
rm -rf hokm_bot/__pycache__ hokm_bot/handlers/__pycache__ \
       hokm_bot/.mplconfig scripts/__pycache__ deploy/github-actions
rm -f *.db hokm_bot/assets/img/charts/*.png

mkdir -p .github/workflows
cp "$SRC/deploy/github-actions/bot.yml" .github/workflows/bot.yml

cat > .gitignore <<'EOF'
__pycache__/
*.pyc
.env
*.db
*.db-journal
bot.log
doctor-report.txt
output/
hokm_bot/.mplconfig/
hokm_bot/assets/img/charts/
.pytest_cache/
EOF

echo "✅ آماده شد: $DST"
echo "   فایل‌ها: $(find . -type f | wc -l)  |  حجم: $(du -sh . | cut -f1)"
