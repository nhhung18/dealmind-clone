"""python -m backend.platform_maintenance [--tenant ID] [--execute]."""

import argparse
import json
import logging
import signal
from threading import Event

from backend.db.base import get_sessionmaker
from backend.services.platform_maintenance import run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true", help="Apply configured retention and overdue deletion")
    parser.add_argument("--tenant", help="Limit to one tenant")
    parser.add_argument("--loop", action="store_true", help="Run maintenance periodically until stopped")
    parser.add_argument("--interval-seconds", type=int, default=3600)
    args = parser.parse_args()
    if args.interval_seconds < 60:
        parser.error("--interval-seconds must be at least 60")
    stop = Event()
    if args.loop:
        signal.signal(signal.SIGTERM, lambda *_: stop.set())
        signal.signal(signal.SIGINT, lambda *_: stop.set())
    while not stop.is_set():
        try:
            with get_sessionmaker()() as db:
                print(json.dumps(run(db, execute=args.execute, tenant_id=args.tenant), ensure_ascii=False), flush=True)
        except Exception as exc:
            if not args.loop:
                raise
            logging.error("Maintenance failed (%s); retry at the next scheduled run", type(exc).__name__)
        if not args.loop or stop.wait(args.interval_seconds):
            break


if __name__ == "__main__":
    main()
