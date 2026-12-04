#!/usr/bin/env bash
# Manual deploy while CI/CD is unavailable: pull code from GitHub, back up data, then run deploy.sh.
# Run on the VM as root (one-time setup: docs/DEPLOY_MANUAL.md):
#   sudo bash /opt/dealmind/repo/deploy/vm/deploy-git.sh                 # deploy origin/main
#   sudo bash /opt/dealmind/repo/deploy/vm/deploy-git.sh dev             # another branch or commit
#   sudo bash /opt/dealmind/repo/deploy/vm/deploy-git.sh main --force    # rebuild even if already deployed
#   sudo bash /opt/dealmind/repo/deploy/vm/deploy-git.sh --backup-only   # back up only
# Never removes volumes: Postgres, MinIO and /app/data are kept; data is backed up before every deploy.
set -euo pipefail

ROOT="${DEALMIND_ROOT:-/opt/dealmind}"
REPO="$ROOT/repo"
KEEP=5            # số bản backup trước deploy giữ lại cho mỗi loại
MIN_FREE_GB=3     # đĩa trống tối thiểu để backup

die() { echo "ERROR: $*" >&2; exit 1; }

backup() {
  local stamp="$1" services free_kb vol prefix target partial index
  local -a files
  free_kb="$(df --output=avail -k "$ROOT" | tail -1)"
  (( free_kb > MIN_FREE_GB * 1024 * 1024 )) \
    || die "Less than ${MIN_FREE_GB} GB free disk, not enough for a backup. Clean up with: docker system prune -f (keeps volumes)"
  mkdir -p "$ROOT/backups"
  umask 077
  exec 9>"$ROOT/backups/.backup.lock"
  flock -w 60 9 || die "Another backup is still running; stopped before deploying."

  services="$(docker compose ps --status running --services 2>/dev/null || true)"
  if grep -qx db <<<"$services"; then
    echo "    Postgres  -> backups/db-$stamp.dump"
    target="$ROOT/backups/db-$stamp.dump"
    partial="$target.partial"
    if ! docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB"' > "$partial" \
      || [[ ! -s "$partial" ]] \
      || ! docker compose exec -T db pg_restore -l < "$partial" > /dev/null; then
      rm -f -- "$partial"
      die "Database backup failed validation; previous backups kept. Stopped before deploying."
    fi
    mv -- "$partial" "$target"
  else
    echo "    Postgres is not running (first deploy?), skipping dump"
  fi

  for vol in minio_data backend_data; do
    if docker volume inspect "dealmind_$vol" > /dev/null 2>&1; then
      echo "    Volume $vol -> backups/$vol-$stamp.tgz"
      target="$ROOT/backups/$vol-$stamp.tgz"
      partial="$target.partial"
      if ! docker run --rm -v "dealmind_$vol:/data:ro" -v "$ROOT/backups:/backup" alpine:3 \
        sh -c 'umask 077; tar czf "$1" -C /data .' sh "/backup/$vol-$stamp.tgz.partial" \
        || ! docker run --rm -v "$ROOT/backups:/backup:ro" alpine:3 \
          tar tzf "/backup/$vol-$stamp.tgz.partial" > /dev/null; then
        rm -f -- "$partial"
        die "Volume backup failed validation ($vol); previous backups kept."
      fi
      chmod 600 -- "$partial"
      mv -- "$partial" "$target"
    fi
  done
  # Chỉ xoá bản cũ do script này tạo; dump hằng đêm của cron (dealmind-YYYY-MM-DD.dump) không đụng tới
  shopt -s nullglob
  for prefix in db- minio_data- backend_data-; do
    files=("$ROOT/backups/$prefix"[0-9]*.dump "$ROOT/backups/$prefix"[0-9]*.tgz)
    for ((index=0; index<${#files[@]}-KEEP; index++)); do
      rm -f -- "${files[index]}"
    done
  done
  shopt -u nullglob
  flock -u 9
  exec 9>&-
}

# Toàn bộ logic nằm trong main(): bash đọc hết file trước khi chạy, nên git fetch đổi chính file này
# giữa chừng cũng không ảnh hưởng lần chạy hiện tại.
main() {
  local ref=main backup_only=0 force=0 arg sha cur stamp tgz script
  for arg in "$@"; do
    case "$arg" in
      --backup-only) backup_only=1 ;;
      --force) force=1 ;;
      -h | --help) sed -n '2,8p' "$0"; exit 0 ;;
      -*) die "Unknown option $arg (see --help)" ;;
      *) ref="$arg" ;;
    esac
  done
  [[ -f "$ROOT/.env" ]] || die "Missing $ROOT/.env (docs/operations/deploy-gcp.md section 6.3)"
  cd "$ROOT"
  cur="$(sed -n 's/^TAG=//p' .env)"

  if (( backup_only )); then
    echo "Backing up data"
    backup "$(date -u +%Y%m%d-%H%M%S)-${cur:0:7}-$$"
    echo "Done. Files in $ROOT/backups:"; ls -lh "$ROOT/backups" | tail -n +2
    return
  fi

  [[ -d "$REPO/.git" ]] || die "$REPO not found. Do the one-time setup in docs/DEPLOY_MANUAL.md"

  echo "[a] Fetching code from GitHub ($ref)"
  git -C "$REPO" fetch --prune --quiet origin
  sha="$(git -C "$REPO" rev-parse --verify --quiet "origin/$ref^{commit}" \
    || git -C "$REPO" rev-parse --verify --quiet "$ref^{commit}")" \
    || die "Branch or commit '$ref' not found on origin"
  if [[ "$sha" == "$cur" ]] && (( ! force )); then
    echo "Already running ${sha:0:12}, nothing to deploy (add --force to rebuild)."
    return
  fi
  echo "    Running: ${cur:0:12}  ->  new: ${sha:0:12}"
  git -C "$REPO" log --oneline -n 20 "$cur..$sha" 2> /dev/null | sed 's/^/      /' || true

  echo "[b] Backing up data before deploy"
  stamp="$(date -u +%Y%m%d-%H%M%S)-${cur:0:7}-$$"
  backup "$stamp"

  echo "[c] Building and restarting (deploy.sh from the new commit)"
  tgz="/tmp/dealmind-src-$sha.tar.gz"
  script="$(mktemp)"
  git -C "$REPO" archive --format=tar.gz -o "$tgz" "$sha"
  git -C "$REPO" show "$sha:deploy/vm/deploy.sh" > "$script"
  if ! bash "$script" "$sha" "$tgz"; then
    rm -f "$script"
    echo "Data volumes were not touched. Backup just taken: backups/*-$stamp.*" >&2
    die "deploy.sh failed. If it failed while building, the old stack is still running; see Troubleshooting in docs/DEPLOY_MANUAL.md"
  fi
  rm -f "$script"

  echo "[d] Checking"
  docker compose ps --format 'table {{.Service}}\t{{.Status}}'
  local domain; domain="$(sed -n 's/^DOMAIN=//p' .env)"
  if curl -fsS --retry 6 --retry-delay 5 --retry-all-errors "https://$domain/api/ready"; then
    echo; echo "Deployed ${sha:0:12}: https://$domain"
  else
    die "https://$domain/api/ready is not responding. Check: docker compose logs --tail=100 backend frontend caddy"
  fi
}

main "$@"; exit
