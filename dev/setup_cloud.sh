#!/usr/bin/env bash
# 클라우드(claude.ai) 컨테이너에 가상 데이터 DB와 웹앱·챗봇 개발 환경을 갖추는 스크립트. 여러 번 실행해도 되고, DB는 매번 새로 만든다
# 사용법(저장소 루트에서, root 권한): bash dev/setup_cloud.sh
set -euo pipefail
cd "$(dirname "$0")/.."

DEV=${DHO_DEV_DIR:-/tmp/dho-dev}   # DB·가상환경·로그를 두는 곳(저장소 밖)
PG=/usr/lib/postgresql/16/bin
URL=postgresql://dho@127.0.0.1:5439/dho   # 이 스크립트가 띄우는 DB만 쓴다(환경변수 DATABASE_URL은 보지 않는다)
mkdir -p "$DEV/cdn"

# 챗봇 패키지는 오래 걸려 뒤에서 함께 받는다
npm_pid=
if [ ! -f chat/node_modules/.package-lock.json ] || [ chat/package-lock.json -nt chat/node_modules/.package-lock.json ]; then
  (cd chat && npm ci --no-audit --no-fund) > "$DEV/npm.log" 2>&1 &
  npm_pid=$!
fi

if [ ! -x "$PG/postgres" ] || [ ! -f /usr/share/postgresql/16/extension/vector.control ]; then
  apt-get update -qq
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq postgresql-16 postgresql-16-pgvector > "$DEV/apt.log" 2>&1
fi

[ -x "$DEV/venv/bin/python" ] || python3 -m venv "$DEV/venv"
"$DEV/venv/bin/pip" install -q --disable-pip-version-check -r requirements.txt

# 화면이 쓰는 CDN 파일 — 컨테이너에서는 jsdelivr가 막혀 있어 npm에서 같은 버전을 받는다(dev/shot.js가 대신 준다)
grep -rhoE 'cdn\.jsdelivr\.net/npm/[^/"]+' templates | sed 's#.*/npm/##' | sort -u | while read -r pkg; do
  [ -d "$DEV/cdn/$pkg/package" ] && continue
  mkdir -p "$DEV/cdn/$pkg"
  tgz=$(cd "$DEV/cdn" && npm pack --silent "$pkg")
  tar xzf "$DEV/cdn/$tgz" -C "$DEV/cdn/$pkg"
done

# PostgreSQL은 root로 못 띄워 postgres 계정으로 돌린다
if [ ! -d "$DEV/pg/data" ]; then
  mkdir -p "$DEV/pg" && chown postgres "$DEV/pg"
  su postgres -c "$PG/initdb -D '$DEV/pg/data' -U dho -A trust -E UTF8 --locale=C.UTF-8" > "$DEV/initdb.log"
fi
if ! su postgres -c "$PG/pg_ctl -D '$DEV/pg/data' status" > /dev/null; then
  su postgres -c "$PG/pg_ctl -D '$DEV/pg/data' -l '$DEV/pg/log' -w -o '-p 5439 -k $DEV/pg -c listen_addresses=127.0.0.1' start" > /dev/null
fi
"$PG/dropdb" -h 127.0.0.1 -p 5439 -U dho --if-exists --force dho 2> /dev/null
"$PG/createdb" -h 127.0.0.1 -p 5439 -U dho dho
export DATABASE_URL=$URL PYTHONPATH=$PWD
"$DEV/venv/bin/python" dev/fake_data.py schema
"$DEV/venv/bin/python" build_refined_all.py > "$DEV/refined.log"
"$DEV/venv/bin/python" dev/fake_data.py items

if [ -n "$npm_pid" ] && ! wait "$npm_pid"; then
  tail -20 "$DEV/npm.log"
  exit 1
fi

cat <<EOF
준비 완료. 실행 예:
  DB 테스트    DATABASE_URL=$URL $DEV/venv/bin/python -m unittest test_ship_builds
  웹앱         DATABASE_URL=$URL ADMIN_TOKEN=dev SECRET_KEY=dev $DEV/venv/bin/python dho_webapp.py   (http://127.0.0.1:5050)
  화면 캡처    node dev/shot.js /ship-build/new $DEV/shot.png   (웹앱을 띄운 뒤)
  챗봇         cd chat && npm run lint && npm run build
EOF
