"""Mubawab scraper (a single implementation for full, incremental and demo runs)."""
import logging
import random
import re
import time
from datetime import datetime, timezone

import requests
from bs4 import BeautifulSoup

log = logging.getLogger(__name__)

BASE_URL = "https://www.mubawab.tn"
LISTING_URL = BASE_URL + "/fr/sc/appartements-a-vendre:p:{page}"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
}
EUR_TO_TND = 3.35

CONDITIONS = {
    "jamais habité / rénové": "good", "rénové": "good", "jamais habité": "new_never_occupied",
    "project neuf": "new_project", "bon état / habitable": "good", "bon état": "good",
    "à rénover": "needs_renovation", "finalisé": "finished",
    "en construction": "under_construction", "en cours de construction": "under_construction",
    "nouvelle construction": "new_construction", "construction": "under_construction",
}
STANDINGS = {"haut standing": "high", "high": "high", "moyen standing": "normal",
             "standing normal": "normal", "économique": "budget"}
# Flag -> words looked for in the amenity list. Matching is kept identical to the
# historical data so that old and new rows stay comparable.
AMENITIES = {
    "HasGarage": ["garage", "parking"], "HasTerrace": ["terrasse"], "HasElevator": ["ascenseur"],
    "CentralAir": ["climatisation"], "CentralHeating": ["chauffage central"],
    "HasSecurity": ["sécurité", "concierge"], "EquippedKitchen": ["cuisine équipée"],
    "DoubleGlazing": ["double vitrage"], "HasBalcony": ["balcon"], "HasPool": ["piscine"],
    "HasGarden": ["jardin"], "IsFurnished": ["meublé"], "SeaView": ["mer"],
    "HasReinforcedDoor": ["porte blindée"], "HasStorageRoom": ["chambre rangement", "débarras"],
    "HasEuropeanLounge": ["salon européen"],
}
DESCRIPTION_SIGNALS = {
    "MentionsSeaView": ["vue mer", "vue sur mer", "bord de mer"],
    "MentionsParking": ["parking"],
    "MentionsLuxury": ["luxe", "luxueux", "prestige", "haut standing"],
    "MentionsNewConstruct": ["jamais habité", "neuf", "nouvelle construction"],
    "MentionsInvestment": ["investissement", "locatif", "rendement"],
    "MentionsCloseToSea": ["plage", "mer", "bord de mer", "front de mer"],
}


class ScraperError(RuntimeError):
    """The site cannot be read or its layout changed: fail loudly, never load bad data."""


def extract_number(text):
    """First integer of a string. Any Unicode space is a thousands separator (U+202F included)."""
    match = re.search(r"\d+", re.sub(r"\s", "", text or ""))
    return int(match.group()) if match else None


def fetch(url, retries=3):
    for attempt in range(1, retries + 1):
        try:
            response = requests.get(url, headers=HEADERS, timeout=15)
            if response.status_code == 200:
                return response.text
            log.warning("HTTP %s for %s", response.status_code, url)
            return None
        except requests.RequestException as exc:
            log.warning("attempt %s/%s failed for %s: %s", attempt, retries, url, exc)
            time.sleep(3)
    return None


def parse_listing_page(html):
    """Return the ad URLs of a results page (promotional project pages excluded)."""
    ad_list = BeautifulSoup(html, "html.parser").find("div", id="adList")
    if ad_list is None:
        raise ScraperError("no #adList on the results page: the site layout changed")
    urls = []
    for box in ad_list.find_all("div", class_=lambda c: c and "listingBox" in c):
        title = box.find("h2")
        link = title.find("a", href=True) if title else None
        if link and "/fr/p/" not in link["href"]:
            href = link["href"]
            urls.append(href if href.startswith("http") else BASE_URL + href)
    return list(dict.fromkeys(urls))


def _text(node):
    return node.get_text(separator=" ", strip=True) if node else ""


def parse_detail(html, url=""):
    """Parse one ad page into a flat record."""
    soup = BeautifulSoup(html, "html.parser")
    row = {"url": url, "scraped_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}

    price = _text(soup.find("h3", class_="orangeTit"))
    number = extract_number(price)
    currency = ("EUR" if "EUR" in price.upper() else "TND") if number else None
    row["OriginalCurrency"] = currency
    row["SalePrice"] = number * EUR_TO_TND if currency == "EUR" else number

    row.update(LotArea=None, TotRmsAbvGrd=None, Bedroom=None, FullBath=None)
    scope = soup.find("div", class_=lambda c: c and "adDetails" in c) or soup
    for feature in scope.find_all("div", class_="adDetailFeature"):
        text = _text(feature.find("span")).lower()
        for word, column in (("m²", "LotArea"), ("pièce", "TotRmsAbvGrd"),
                             ("chambre", "Bedroom"), ("bain", "FullBath")):
            if word in text:
                row[column] = extract_number(text)
                break

    location = re.sub(r"\s+", " ", _text(soup.find("h3", class_="greyTit"))).strip()
    parts = location.split(" à ", 1) if " à " in location else location.split(",", 1)
    row["Neighborhood"] = parts[0].strip() or None
    row["City"] = parts[-1].strip() or None

    row.update(PropertyType=None, PropertyCondition=None, FloorNumber=None, IsGroundFloor=0,
               Standing=None, IsHighStanding=0, IsOffPlan=0, DeliveryDate=None)
    for feature in soup.find_all("div", class_="adMainFeature"):
        label = _text(feature.find("p", class_="adMainFeatureContentLabel")).lower()
        value = _text(feature.find("p", class_="adMainFeatureContentValue"))
        if not value:
            continue
        if "type de bien" in label:
            row["PropertyType"] = value
        elif "état" in label or "etat" in label:
            row["PropertyCondition"] = CONDITIONS.get(value.lower(), value.lower())
        elif "étage" in label:
            row["FloorNumber"] = extract_number(value)
            row["IsGroundFloor"] = int(row["FloorNumber"] == 0 or "rez" in value.lower())
        elif "standing" in label:
            row["Standing"] = STANDINGS.get(value.lower(), value.lower())
            row["IsHighStanding"] = int(row["Standing"] == "high")
        elif "livraison" in label:
            row["DeliveryDate"], row["IsOffPlan"] = value, 1

    title = _text(soup.find("h1", class_="searchTitle")).lower()
    row["IsDuplex"] = int("duplex" in title)
    row["IsPenthouse"] = int("penthouse" in title)
    row["IsStudio"] = int(any(k in title for k in ("studio", "s0", "s 0")))
    row["IsNew"] = int(any(k in title for k in ("jamais habité", "neuf")))
    if not row["IsHighStanding"] and "haut standing" in title:
        row["IsHighStanding"], row["Standing"] = 1, "high"

    block = soup.find("div", class_="blockProp")
    description = _text(block.find("p") if block else None).lower()
    for column, words in DESCRIPTION_SIGNALS.items():
        row[column] = int(any(w in description for w in words))

    amenities = [_text(a.find("p")).lower() for a in soup.find_all("div", class_="adFeature")]
    for column, words in AMENITIES.items():
        row[column] = int(any(w in a for a in amenities for w in words))

    # The ad page embeds the coordinates of its location.
    for column, field in (("lat", "latField"), ("lon", "lngField")):
        node = soup.find("input", id=field)
        try:
            row[column] = float(node["value"]) if node else None
        except (KeyError, ValueError):
            row[column] = None
    return row


def fingerprint(row):
    """Stable identity of an ad: 250000, 250000.0 and "250000" are the same price."""
    def norm(value):
        if value is None or value != value:  # NaN
            return ""
        try:
            return f"{float(value):g}"
        except (TypeError, ValueError):
            return " ".join(str(value).split()).casefold()
    return tuple(norm(row.get(c)) for c in ("SalePrice", "LotArea", "Bedroom", "City", "Neighborhood"))


def scrape(max_pages=1, max_ads=None, known_fingerprints=frozenset(), known_urls=frozenset(),
           delay=(1.5, 2.5)):
    """Return new, priced ads. `max_ads` stops early (max_ads=1 is the live demo)."""
    seen = set(known_fingerprints)
    rows = []
    for page in range(1, max_pages + 1):
        html = fetch(LISTING_URL.format(page=page))
        if html is None:
            raise ScraperError(f"results page {page} could not be downloaded")
        urls = parse_listing_page(html)
        if not urls:
            raise ScraperError(f"results page {page} contains no ad")
        log.info("page %s: %s ads", page, len(urls))
        for url in urls:
            if url in known_urls:
                continue
            time.sleep(random.uniform(*delay))
            detail = fetch(url)
            if detail is None:
                continue
            row = parse_detail(detail, url)
            if row["SalePrice"] is None:
                log.info("skipped (price on request): %s", url)
            elif fingerprint(row) in seen:
                log.info("skipped (already known): %s", url)
            else:
                seen.add(fingerprint(row))
                rows.append(row)
                log.info("new ad: %s %s TND, %s m², %s", row["City"], row["SalePrice"],
                         row["LotArea"], url)
                if max_ads and len(rows) >= max_ads:
                    validate(rows)
                    return rows
    validate(rows)
    return rows


def validate(rows):
    """Guard against silent parsing breakage such as truncated prices."""
    prices = sorted(r["SalePrice"] for r in rows)
    if prices and prices[len(prices) // 2] < 10_000:
        raise ScraperError(f"median price {prices[len(prices) // 2]} TND is implausible")
