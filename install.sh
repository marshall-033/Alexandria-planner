#!/bin/sh
# Alexandria Planner: install with one command.
#   curl -fsSL https://raw.githubusercontent.com/marshall-033/Alexandria-planner/main/install.sh | sh
# Creates ./alexandria-planner with docker-compose.yml and a .env holding a fresh database password,
# then starts the stack. Run it again in the same place to update (your data and .env are kept).
# Options (environment): PLANNER_DIR (folder), PLANNER_PORT (host port, default 8000), PLANNER_BASE_URL.
set -eu

REPO="marshall-033/Alexandria-planner"
REF="${PLANNER_REF:-main}"
RAW="https://raw.githubusercontent.com/$REPO/$REF"
DIR="${PLANNER_DIR:-$PWD/alexandria-planner}"
PORT="${PLANNER_PORT:-8000}"

say() { printf '\033[1m%s\033[0m\n' "$*"; }
die() { printf 'Error: %s\n' "$*" >&2; exit 1; }

command -v docker >/dev/null 2>&1 || die "Docker is not installed. Get it at https://docs.docker.com/engine/install/ and run this again."
docker compose version >/dev/null 2>&1 || die "Docker Compose v2 is missing (the 'docker compose' command)."
docker info >/dev/null 2>&1 || die "Cannot talk to Docker. Run as a user in the 'docker' group, or with sudo."
if command -v curl >/dev/null 2>&1; then get() { curl -fsSL "$1" -o "$2"; }; ping_app() { curl -fsS "$1" >/dev/null 2>&1; }
elif command -v wget >/dev/null 2>&1; then get() { wget -qO "$2" "$1"; }; ping_app() { wget -qO /dev/null "$1"; }
else die "Need curl or wget."; fi

say "Installing Alexandria Planner into $DIR"
mkdir -p "$DIR/deploy/updater" "$DIR/updater"
cd "$DIR"
get "$RAW/docker-compose.yml" docker-compose.yml
get "$RAW/deploy/updater/updater.sh" deploy/updater/updater.sh
# the compose file can build from source; an install only pulls the published image
sed -i.bak '/^    build: \.$/d' docker-compose.yml && rm -f docker-compose.yml.bak

if [ ! -f .env ]; then
  if command -v openssl >/dev/null 2>&1; then PW=$(openssl rand -hex 24)
  else PW=$(LC_ALL=C tr -dc 'A-Za-z0-9' </dev/urandom | head -c 40); fi
  HOST=$(hostname -I 2>/dev/null | awk '{print $1}')
  [ -n "$HOST" ] || HOST=localhost
  (umask 077 && : > .env)  # the database password is never readable by others, not even for a moment
  cat > .env <<EOF
# Created by install.sh. Keep this file: it holds the database password.
POSTGRES_PASSWORD=$PW
PLANNER_BASE_URL=${PLANNER_BASE_URL:-http://$HOST:$PORT}
PLANNER_PORT=$PORT
PLANNER_TAG=stable
PLANNER_BETA_TAG=beta
EOF
  chmod 600 .env
  say "Created .env with a new database password"
fi
chown -R 1000:1000 updater 2>/dev/null || true

docker compose pull app db updater
docker compose up -d app db updater

URL=$(sed -n 's/^PLANNER_BASE_URL=//p' .env)
printf 'Waiting for the Planner to start'
i=0
until ping_app "http://127.0.0.1:$(sed -n 's/^PLANNER_PORT=//p' .env)/api/setup"; do
  i=$((i + 1)); [ $i -gt 60 ] && { echo; die "it did not answer in 2 minutes. See: docker compose logs app"; }
  printf '.'; sleep 2
done
echo
say "Done. Open $URL and create the first administrator."
say "Behind a reverse proxy with HTTPS? Set PLANNER_BASE_URL in $DIR/.env and run: docker compose up -d"
