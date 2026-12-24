"""Storage: PostgreSQL in Docker, SQLite for local runs and tests."""
import pandas as pd
from sqlalchemy import create_engine, inspect

from . import config


def engine(url=None):
    url = url or config.DATABASE_URL
    if url.startswith("sqlite"):
        config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    return create_engine(url)


def read(table, eng=None):
    eng = eng or engine()
    if not inspect(eng).has_table(table):
        return pd.DataFrame()
    # SQLAlchemy returns a str subclass for column names, which scikit-learn rejects.
    return pd.read_sql_table(table, eng).rename(columns=str)


def write(df, table, eng=None, if_exists="append"):
    df.to_sql(table, eng or engine(), if_exists=if_exists, index=False)
