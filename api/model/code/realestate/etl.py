"""Extract (scraper) -> Load (raw_listings) -> Transform (clean_listings) -> snapshot for DVC."""
import logging

import pandas as pd

from . import config, db, geo, scraping
from .features import clean
from .schema import COLUMNS, FLAG_COLUMNS, NUMERIC_COLUMNS, TEXT_COLUMNS

log = logging.getLogger(__name__)


def conform(df):
    """Give every batch the same columns and types, so tables never drift."""
    df = df.reindex(columns=COLUMNS)
    for column in NUMERIC_COLUMNS:
        df[column] = pd.to_numeric(df[column], errors="coerce").astype(float)
    for column in FLAG_COLUMNS:
        df[column] = pd.to_numeric(df[column], errors="coerce").fillna(0).astype(int)
    for column in TEXT_COLUMNS + ["url", "scraped_at"]:
        df[column] = df[column].astype(object).where(df[column].notna(), None)
    return df


def import_history(path, eng=None):
    """One-off: load last year's CSV (raw + geo columns) instead of scraping for 8 hours."""
    eng = eng or db.engine()
    if len(db.read("raw_listings", eng)):
        log.info("raw_listings already filled, nothing imported")
        return 0
    df = conform(pd.read_csv(path, encoding="utf-8-sig"))
    db.write(df, "raw_listings", eng)
    log.info("imported %s historical listings", len(df))
    return len(df)


def scrape_and_load(max_pages=1, max_ads=None, eng=None, scraper=scraping.scrape):
    """Scrape new ads, geocode them and append them to raw_listings."""
    eng = eng or db.engine()
    existing = db.read("raw_listings", eng)
    records = existing.to_dict("records")
    rows = scraper(
        max_pages=max_pages, max_ads=max_ads,
        known_fingerprints={scraping.fingerprint(r) for r in records},
        known_urls={r["url"] for r in records if r.get("url")},
    )
    if not rows:
        log.info("no new listing")
        return 0
    db.write(conform(pd.DataFrame(geo.enrich(rows))), "raw_listings", eng)
    log.info("loaded %s new listing(s); raw_listings now holds %s", len(rows),
             len(existing) + len(rows))
    return len(rows)


def transform(eng=None):
    """Clean the raw table and export the snapshot that DVC versions."""
    eng = eng or db.engine()
    raw = db.read("raw_listings", eng)
    if raw.empty:
        raise RuntimeError("raw_listings is empty: run import-history or scrape first")
    cleaned = clean(raw)
    db.write(cleaned, "clean_listings", eng, if_exists="replace")
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    raw.reindex(columns=COLUMNS).to_csv(config.SNAPSHOT, index=False, lineterminator="\n")
    log.info("transform: %s raw -> %s clean rows; snapshot %s", len(raw), len(cleaned),
             config.SNAPSHOT)
    return len(cleaned)
