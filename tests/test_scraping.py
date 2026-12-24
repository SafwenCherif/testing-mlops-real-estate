import pytest
from conftest import FIXTURES

from realestate import geo, scraping

LISTING = ('<div id="adList"><div class="listingBox"><h2><a href="/fr/p/1/project">x</a></h2></div>'
           + "".join(f'<div class="listingBox"><h2><a href="/fr/a/{i}/ad">x</a></h2></div>'
                     for i in (1, 2, 3)) + "</div>")
AD = (FIXTURES / "ad.html").read_text(encoding="utf-8")


@pytest.mark.parametrize("text,value", [("480\u202f000 TND", 480000), ("480\xa0000 TND", 480000),
                                        ("480 000 TND", 480000), ("Prix à consulter", None)])
def test_price_spaces(text, value):
    assert scraping.extract_number(text) == value


def test_parse_saved_ad():
    row = scraping.parse_detail(AD)
    assert (row["SalePrice"], row["LotArea"], row["Bedroom"], row["FullBath"]) == (480000, 160, 3, 2)
    assert (row["Neighborhood"], row["City"]) == ("Cité Ennasr 1", "Ariana")
    assert (row["FloorNumber"], row["PropertyCondition"]) == (2, "good")
    assert row["HasElevator"] == 1 and (row["lat"], row["lon"]) == (36.8625, 10.19556)


def test_fingerprint_ignores_number_formatting():
    a = {"SalePrice": 250000, "LotArea": 90, "Bedroom": 2, "City": "Sousse", "Neighborhood": "Sahloul"}
    b = {**a, "SalePrice": "250000.0", "LotArea": 90.0, "City": "sousse"}
    assert scraping.fingerprint(a) == scraping.fingerprint(b)


@pytest.fixture
def offline(monkeypatch):
    monkeypatch.setattr(scraping, "fetch", lambda url: LISTING if ":p:" in url else AD)


def test_demo_scrape_takes_one_ad(offline):
    rows = scraping.scrape(max_pages=1, max_ads=1, delay=(0, 0))
    assert [r["url"] for r in rows] == ["https://www.mubawab.tn/fr/a/1/ad"]


def test_known_ads_are_skipped(offline):
    known = {scraping.fingerprint(scraping.parse_detail(AD))}
    assert scraping.scrape(known_fingerprints=known, delay=(0, 0)) == []


def test_layout_change_fails_loudly(monkeypatch):
    monkeypatch.setattr(scraping, "fetch", lambda url: "<html></html>")
    with pytest.raises(scraping.ScraperError):
        scraping.scrape(delay=(0, 0))


def test_truncated_prices_are_rejected():
    with pytest.raises(scraping.ScraperError):
        scraping.validate([{"SalePrice": 197}, {"SalePrice": 480}])


def test_geo_sources():
    assert geo.locate({"lat": 1.0, "lon": 2.0})[2] == "ad page"
    assert geo.locate({"Neighborhood": "Sahloul", "City": "Sahloul"})[2] == "manual table"
    assert geo.locate({"City": "X"}, geocoder=lambda q: (3.0, 4.0))[2] == "nominatim"
