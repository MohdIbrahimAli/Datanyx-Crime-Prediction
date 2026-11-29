"""Run news ingestion once or on a schedule, appending new articles to data/raw/raw_news.csv.

    python -m backend.ingestion.scheduler --once                 # one run, RSS + GDELT
    python -m backend.ingestion.scheduler --once --no-gdelt      # RSS only (fast)
    python -m backend.ingestion.scheduler --interval 30          # every 30 minutes until stopped
"""
from __future__ import annotations

import argparse
import logging

from backend.ingestion import gdelt, rss
from backend.ingestion.common import RAW_NEWS_CSV, append_new, is_recent

log = logging.getLogger("ingestion")


def run_once(use_gdelt: bool = True, gdelt_timespan: str = "1d", max_age_days: int = 30) -> int:
    records = rss.collect()
    if use_gdelt:
        records += gdelt.collect(timespan=gdelt_timespan)
    recent = [r for r in records if is_recent(r, max_age_days)]
    written = append_new(recent)
    log.info("collected %d relevant, %d within %d days, %d new -> %s",
             len(records), len(recent), max_age_days, written, RAW_NEWS_CSV)
    return written


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--once", action="store_true", help="run a single collection and exit")
    ap.add_argument("--interval", type=int, default=30, help="minutes between runs (default 30)")
    ap.add_argument("--no-gdelt", action="store_true", help="skip the GDELT API")
    ap.add_argument("--gdelt-timespan", default="1d", help="GDELT look-back window, e.g. 1d, 3d, 12h")
    ap.add_argument("--max-age-days", type=int, default=30, help="drop articles published longer ago (default 30)")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    if args.once:
        run_once(not args.no_gdelt, args.gdelt_timespan, args.max_age_days)
        return

    from apscheduler.schedulers.blocking import BlockingScheduler

    sched = BlockingScheduler(timezone="Asia/Kolkata")
    sched.add_job(run_once, "interval", minutes=args.interval, args=[not args.no_gdelt, args.gdelt_timespan, args.max_age_days],
                  max_instances=1, coalesce=True)
    run_once(not args.no_gdelt, args.gdelt_timespan, args.max_age_days)
    log.info("scheduled every %d min; Ctrl+C to stop", args.interval)
    try:
        sched.start()
    except (KeyboardInterrupt, SystemExit):
        pass


if __name__ == "__main__":
    main()
