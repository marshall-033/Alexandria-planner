#!/bin/sh
# Planner sidecar updater: applies app/app-beta updates from /updater/request.json.

set -u

UPDATER_DIR="/updater"
REQUEST_FILE="$UPDATER_DIR/request.json"
LAST_REQUEST_FILE="$UPDATER_DIR/last-request.json"
STATUS_FILE="$UPDATER_DIR/status.json"
HEARTBEAT_FILE="$UPDATER_DIR/heartbeat"

STOP=0
HB_PID=""

stop_handler() {
  STOP=1
  if [ -n "$HB_PID" ]; then
    kill "$HB_PID" 2>/dev/null || true
  fi
}

trap 'stop_handler' INT TERM

# Make created files writable for uid 1000 as well (Synology app container user).
umask 000

iso_now() {
  date -u +"%Y-%m-%dT%H:%M:%SZ"
}

json_escape() {
  # Escape for JSON string values: backslash, quote and newlines.
  printf "%s" "$1" | sed ':a;N;$!ba;s/\\/\\\\/g;s/"/\\"/g;s/\r//g;s/\n/\\n/g'
}

last_lines() {
  # Keep only the last ~20 lines with plain sed.
  printf "%s\n" "$1" | sed -e :a -e '$q;N;21,$D;ba'
}

write_status() {
  state=$1
  message=${2-}
  finished_at=${3-}
  version=${4-}

  msg_esc=$(json_escape "$message")
  if [ -n "$finished_at" ]; then
    finished_json="\"$finished_at\""
  else
    finished_json="null"
  fi
  if [ -n "$version" ]; then
    ver_esc=$(json_escape "$version")
    version_json="\"$ver_esc\""
  else
    version_json="null"
  fi

  tmp="$STATUS_FILE.tmp.$$"
  cat >"$tmp" <<EOF
{"state":"$state","message":"$msg_esc","finished_at":$finished_json,"version":$version_json}
EOF
  mv "$tmp" "$STATUS_FILE"
}

read_json_field() {
  key=$1
  body=$2
  printf "%s\n" "$body" | sed -n "s/.*\"$key\"[[:space:]]*:[[:space:]]*\"\\([^\"]*\\)\".*/\\1/p" | sed -n '1p'
}

compose_meta() {
  HOST="$(hostname)"
  PROJ="$(docker inspect "$HOST" --format '{{ index .Config.Labels "com.docker.compose.project" }}' 2>/dev/null || true)"
  WD="$(docker inspect "$HOST" --format '{{ index .Config.Labels "com.docker.compose.project.working_dir" }}' 2>/dev/null || true)"
  [ -n "$PROJ" ] && [ -n "$WD" ]
}

service_defined() {
  svc=$1
  compose_file=$2
  grep -q "^[[:space:]]*$svc:[[:space:]]*$" "$compose_file"
}

finalize_request() {
  if [ -f "$REQUEST_FILE" ]; then
    mv "$REQUEST_FILE" "$LAST_REQUEST_FILE" 2>/dev/null || true
  fi
}

process_request() {
  if [ ! -f "$REQUEST_FILE" ]; then
    return 0
  fi

  request_body="$(cat "$REQUEST_FILE" 2>/dev/null || true)"
  req_id="$(read_json_field id "$request_body")"
  target="$(read_json_field target "$request_body")"
  version="$(read_json_field version "$request_body")"

  case "$target" in
    stable) svc="app" ;;
    beta) svc="app-beta" ;;
    *)
      write_status failed "Request $req_id: unknown target '$target'." "$(iso_now)" "$version"
      finalize_request
      return 1
      ;;
  esac

  if ! compose_meta; then
    write_status failed "Request $req_id: could not read compose labels from updater container." "$(iso_now)" "$version"
    finalize_request
    return 1
  fi

  if [ "$STOP" -eq 1 ]; then
    write_status failed "Request $req_id: updater stopped before start." "$(iso_now)" "$version"
    finalize_request
    return 1
  fi

  mkdir -p "$(dirname "$WD")"
  ln -sfn /project "$WD"

  if [ -f "$WD/compose.yaml" ]; then
    COMPOSE_FILE="$WD/compose.yaml"
  elif [ -f "$WD/docker-compose.yml" ]; then
    COMPOSE_FILE="$WD/docker-compose.yml"
  else
    write_status failed "Request $req_id: compose file not found in $WD." "$(iso_now)" "$version"
    finalize_request
    return 1
  fi

  if [ "$svc" = "app-beta" ] && ! service_defined "$svc" "$COMPOSE_FILE"; then
    write_status failed "Request $req_id: service app-beta is not defined in compose file." "$(iso_now)" "$version"
    finalize_request
    return 1
  fi

  write_status running "Request $req_id: updating $svc to v$version." "" "$version"

  pull_out="$(docker compose -p "$PROJ" --project-directory "$WD" -f "$COMPOSE_FILE" pull "$svc" 2>&1)"
  if [ $? -ne 0 ]; then
    msg="$(last_lines "$pull_out")"
    [ -n "$msg" ] || msg="docker compose pull failed."
    write_status failed "Request $req_id: $msg" "$(iso_now)" "$version"
    finalize_request
    return 1
  fi

  up_out="$(docker compose -p "$PROJ" --project-directory "$WD" -f "$COMPOSE_FILE" up -d --no-deps "$svc" 2>&1)"
  if [ $? -ne 0 ]; then
    msg="$(last_lines "$up_out")"
    [ -n "$msg" ] || msg="docker compose up failed."
    write_status failed "Request $req_id: $msg" "$(iso_now)" "$version"
    finalize_request
    return 1
  fi

  cid="$(docker compose -p "$PROJ" --project-directory "$WD" -f "$COMPOSE_FILE" ps -q "$svc" 2>/dev/null || true)"
  if [ -z "$cid" ]; then
    write_status failed "Request $req_id: could not resolve container id for $svc." "$(iso_now)" "$version"
    finalize_request
    return 1
  fi

  waited=0
  while [ "$waited" -lt 120 ]; do
    if [ "$STOP" -eq 1 ]; then
      write_status failed "Request $req_id: updater stopped while waiting for $svc." "$(iso_now)" "$version"
      finalize_request
      return 1
    fi
    state="$(docker inspect "$cid" --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{if .State.Running}}running{{else}}stopped{{end}}{{end}}' 2>/dev/null || true)"
    case "$state" in
      healthy|running)
        write_status done "Request $req_id: updated $svc to v$version." "$(iso_now)" "$version"
        finalize_request
        return 0
        ;;
      unhealthy|exited|dead)
        write_status failed "Request $req_id: container state is '$state'." "$(iso_now)" "$version"
        finalize_request
        return 1
        ;;
    esac
    sleep 1
    waited=$((waited + 1))
  done

  write_status failed "Request $req_id: timeout waiting for $svc to become healthy/running." "$(iso_now)" "$version"
  finalize_request
  return 1
}

write_status idle "Updater is idle." "" ""

heartbeat_loop() {
  while [ "$STOP" -eq 0 ]; do
    touch "$HEARTBEAT_FILE" 2>/dev/null || true
    sleep 5
  done
}

heartbeat_loop &
HB_PID=$!

while [ "$STOP" -eq 0 ]; do
  if [ -f "$REQUEST_FILE" ]; then
    process_request
  fi
  [ "$STOP" -eq 0 ] || break
  sleep 5
done

if [ -n "$HB_PID" ]; then
  kill "$HB_PID" 2>/dev/null || true
fi

exit 0
