import pandas as pd
from conftest import FIXTURES

from realestate import config, db, drift, etl, scraping
from realestate.features import FeatureBuilder, clean, is_test


def test_etl_appends_new_ad_and_snapshots(tmp_path, monkeypatch, sample):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "SNAPSHOT", tmp_path / "listings.csv")
    eng = db.engine(f"sqlite:///{tmp_path / 't.db'}")
    assert etl.import_history(FIXTURES / "sample.csv", eng) == len(sample)
    ad = scraping.parse_detail((FIXTURES / "ad.html").read_text(encoding="utf-8"), "u1")
    assert etl.scrape_and_load(eng=eng, scraper=lambda **kw: [ad]) == 1
    assert etl.transform(eng) > 200
    assert len(pd.read_csv(tmp_path / "listings.csv")) == len(sample) + 1


def test_split_is_stable_when_data_grows(sample):
    data = clean(sample)
    assert (is_test(data)[:100] == is_test(data.iloc[:100])).all()


def test_features_learn_from_training_rows_only(sample):
    data = clean(sample)
    train = data.iloc[:150]
    builder = FeatureBuilder().fit(train)
    assert builder.medians_["LotArea"] == train["LotArea"].median()
    assert not builder.transform(data.iloc[150:]).isna().any().any()


def test_drift_detects_a_shift(sample):
    shifted = sample.assign(LotArea=sample["LotArea"] * 3)
    report = drift.detect(sample, shifted).set_index("feature")
    assert report.loc["LotArea", "drift"] == 1 and report.loc["Bedroom", "drift"] == 0
