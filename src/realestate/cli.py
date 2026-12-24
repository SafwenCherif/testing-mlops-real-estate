"""One command per pipeline stage, used by Airflow, CI, Jenkins and by hand.

    python -m realestate.cli run --demo      # full chain with one freshly scraped ad
"""
import argparse
import logging
import os

from . import drift, etl, training, versioning

STAGES = ["import-history", "scrape", "transform", "version", "train", "export", "drift"]


def run_stage(stage, args):
    logging.getLogger("realestate").info("=" * 20 + f" {stage.upper()} " + "=" * 20)
    if stage == "import-history":
        etl.import_history(args.csv)
    elif stage == "scrape":
        etl.scrape_and_load(args.max_pages, args.max_ads)
    elif stage == "transform":
        etl.transform()
    elif stage == "version":
        versioning.version_data()
    elif stage == "train":
        training.train()
    elif stage == "export":
        training.export()
    elif stage == "drift":
        drift.run()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("stage", choices=STAGES + ["run"])
    parser.add_argument("--demo", action="store_true", help="1 results page, 1 new ad")
    parser.add_argument("--max-pages", type=int, default=int(os.getenv("MAX_PAGES", "2")))
    parser.add_argument("--max-ads", type=int, default=int(os.getenv("MAX_ADS", "0")) or None)
    parser.add_argument("--csv", default=os.getenv("HISTORY_CSV", "data/history.csv"))
    args = parser.parse_args(argv)
    if args.demo:
        args.max_pages, args.max_ads = 1, 1
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s | %(message)s")
    stages = STAGES[1:] if args.stage == "run" else [args.stage]
    for stage in stages:
        run_stage(stage, args)


if __name__ == "__main__":
    main()
