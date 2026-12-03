#!/usr/bin/env python3
"""
Manual AI-log uploader — run this by hand after a push.

Unlike scripts/submit_log.py (which runs from the pre-push hook and stays
silent so it never blocks a push), this script is loud: it prints what it is
about to send, retries transient errors, and exits non-zero when anything
fails, so you can actually see whether the grader received your logs.

Usage:
  python scripts/upload_ai_log.py                 # upload .ai-log/session.jsonl
  python scripts/upload_ai_log.py --dry-run       # preview only, send nothing
  python scripts/upload_ai_log.py --keep          # upload but don't rotate the log
  python scripts/upload_ai_log.py --archive -y    # re-upload every archived day
  python scripts/upload_ai_log.py --all -y        # session + archives
  python scripts/upload_ai_log.py --file .ai-log/archive/2026-09-23.jsonl

Requires in .env (already provided by the instructor):
  AI_LOG_SERVER, AI_LOG_API_KEY, AI_LOG_DIR
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

SERVER_URL = os.environ.get("AI_LOG_SERVER", "")
API_KEY = os.environ.get("AI_LOG_API_KEY", "")
LOG_DIR = Path(os.environ.get("AI_LOG_DIR", ".ai-log"))
LOG_FILE = LOG_DIR / "session.jsonl"
ARCHIVE_DIR = LOG_DIR / "archive"

BATCH_LIMIT = 500   # must match the server's MAX_BATCH_ENTRIES or we get a 422
MAX_ATTEMPTS = 3
TIMEOUT = 20


def log(msg):
    print(f"[ai-log] {msg}", file=sys.stderr)


# --------------------------------------------------------------------------
# network
# --------------------------------------------------------------------------

def post_batch(entries):
    """POST one batch. Retries transient errors. Raises RuntimeError on failure."""
    payload = json.dumps({"entries": entries}, ensure_ascii=False).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if API_KEY:
        headers["Authorization"] = f"Bearer {API_KEY}"

    last_err = "unknown error"
    for attempt in range(1, MAX_ATTEMPTS + 1):
        req = urllib.request.Request(
            SERVER_URL, data=payload, headers=headers, method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                return resp.status
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace").strip()[:300]
            last_err = f"HTTP {e.code} — {body}"
            # 4xx means the request itself is wrong; retrying changes nothing.
            if 400 <= e.code < 500 and e.code not in (408, 429):
                break
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            last_err = str(getattr(e, "reason", e))

        if attempt < MAX_ATTEMPTS:
            wait = 2 ** attempt
            log(f"⚠️  {last_err} — retrying in {wait}s ({attempt}/{MAX_ATTEMPTS - 1})")
            time.sleep(wait)

    raise RuntimeError(last_err)


# --------------------------------------------------------------------------
# file handling
# --------------------------------------------------------------------------

def read_records(path):
    """Return [(raw_line, parsed_entry_or_None)] preserving original order."""
    records = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            stripped = line.strip()
            if not stripped:
                records.append((line, None))
                continue
            try:
                records.append((line, json.loads(stripped)))
            except json.JSONDecodeError:
                records.append((line, None))
    return records


def archive_lines(lines):
    """Append lines to today's archive file. Never overwrites existing data."""
    if not lines:
        return None
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    target = ARCHIVE_DIR / f"{today}.jsonl"
    with open(target, "a", encoding="utf-8") as dst:
        dst.writelines(lines)
    return target


def restore_lines(lines):
    """Put unsent lines back at the FRONT of LOG_FILE, keeping order intact.

    A hook may have appended new entries while we were uploading, so we
    prepend rather than overwrite.
    """
    if not lines:
        return
    newer = LOG_FILE.read_text(encoding="utf-8") if LOG_FILE.exists() else ""
    with open(LOG_FILE, "w", encoding="utf-8") as f:
        f.writelines(lines)
        f.write(newer)


# --------------------------------------------------------------------------
# upload
# --------------------------------------------------------------------------

def upload_records(records, label, dry_run):
    """Upload the valid entries in `records` batch by batch.

    Returns (sent_count, unsent_lines). `unsent_lines` is empty on full success.
    """
    valid = [(i, e) for i, (_, e) in enumerate(records) if e is not None]
    dropped = sum(1 for line, e in records if e is None and line.strip())

    if dropped:
        log(f"⚠️  {label}: skipped {dropped} unparseable line(s)")

    if not valid:
        log(f"{label}: no valid entries — nothing to send")
        return 0, []

    batches = [valid[i:i + BATCH_LIMIT] for i in range(0, len(valid), BATCH_LIMIT)]
    log(f"{label}: {len(valid)} entries in {len(batches)} batch(es)")

    if dry_run:
        first = valid[0][1]
        last = valid[-1][1]
        log(f"  ↳ first: {first.get('ts', '?')}  {first.get('event', '?')}")
        log(f"  ↳ last : {last.get('ts', '?')}  {last.get('event', '?')}")
        log("  ↳ DRY RUN — nothing sent")
        return 0, []

    sent = 0
    sent_upto = 0   # index into `records`, exclusive
    for n, batch in enumerate(batches, 1):
        try:
            status = post_batch([e for _, e in batch])
        except RuntimeError as err:
            log(f"❌ {label}: batch {n}/{len(batches)} failed — {err}")
            unsent = [line for line, _ in records[sent_upto:]]
            return sent, unsent
        sent += len(batch)
        sent_upto = batch[-1][0] + 1
        log(f"  ↳ batch {n}/{len(batches)}: {len(batch)} entries → {status}")

    return sent, []


def upload_live(dry_run, keep):
    """Upload .ai-log/session.jsonl, then rotate it into the archive."""
    if not LOG_FILE.exists() or LOG_FILE.stat().st_size == 0:
        log(f"{LOG_FILE}: empty — nothing to upload")
        return True

    if dry_run:
        sent, _ = upload_records(read_records(LOG_FILE), str(LOG_FILE), True)
        return True

    # Atomic rename first: entries written by a hook after this point land in a
    # fresh session.jsonl instead of the batch we are about to send.
    pending = LOG_FILE.with_name(f"session.pending.{int(time.time())}.jsonl")
    try:
        LOG_FILE.rename(pending)
    except FileNotFoundError:
        log(f"{LOG_FILE}: empty — nothing to upload")
        return True

    records = read_records(pending)
    sent, unsent = upload_records(records, str(LOG_FILE), False)

    if keep:
        restore_lines([line for line, _ in records])
        pending.unlink()
        log(f"--keep: {LOG_FILE} left untouched ({sent} entries sent)")
        return not unsent

    sent_lines = [line for line, _ in records[:len(records) - len(unsent)]]
    archived = archive_lines(sent_lines)
    pending.unlink()
    restore_lines(unsent)

    if archived and sent_lines:
        log(f"archived {len(sent_lines)} line(s) → {archived}")
    if unsent:
        log(f"⚠️  {len(unsent)} line(s) kept in {LOG_FILE} for the next run")
        return False
    return True


def upload_archive_file(path, dry_run):
    if not path.exists() or path.stat().st_size == 0:
        log(f"{path}: empty — skipped")
        return True
    _, unsent = upload_records(read_records(path), str(path), dry_run)
    return not unsent


# --------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(
        description="Manually upload AI logs to the grading server.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__.split("Usage:")[1].split("Requires")[0].strip(),
    )
    ap.add_argument("--file", help="upload one specific .jsonl file")
    ap.add_argument("--archive", action="store_true",
                    help="re-upload every file in .ai-log/archive/")
    ap.add_argument("--all", action="store_true",
                    help="upload the live session AND all archives")
    ap.add_argument("--dry-run", action="store_true",
                    help="show what would be sent, send nothing")
    ap.add_argument("--keep", action="store_true",
                    help="upload the live log but do not rotate/clear it")
    ap.add_argument("-y", "--yes", action="store_true",
                    help="skip the re-upload confirmation for archives")
    args = ap.parse_args()

    if not SERVER_URL and not args.dry_run:
        log("❌ AI_LOG_SERVER is not set. Check your .env file.")
        return 1
    if not API_KEY and not args.dry_run:
        log("⚠️  AI_LOG_API_KEY is empty — the server will likely reject this.")

    log(f"server: {SERVER_URL or '(unset)'}")

    ok = True

    if args.file:
        path = Path(args.file)
        if not path.exists():
            log(f"❌ {path}: not found")
            return 1
        ok &= upload_archive_file(path, args.dry_run)
        return 0 if ok else 1

    do_live = args.all or not args.archive
    do_archive = args.all or args.archive

    if do_archive and not args.dry_run and not args.yes:
        log("Archives were already submitted once — re-uploading may duplicate them.")
        try:
            answer = input("[ai-log] Continue? [y/N] ").strip().lower()
        except EOFError:
            answer = ""
        if answer not in ("y", "yes"):
            log("aborted by user")
            return 1

    if do_live:
        ok &= upload_live(args.dry_run, args.keep)

    if do_archive:
        files = sorted(ARCHIVE_DIR.glob("*.jsonl")) if ARCHIVE_DIR.exists() else []
        if not files:
            log(f"{ARCHIVE_DIR}: no archived logs found")
        for path in files:
            ok &= upload_archive_file(path, args.dry_run)

    log("✅ done" if ok else "❌ finished with errors — see above")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
