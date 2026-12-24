"""Geo-enrichment: coordinates from the ad page, then a checked table, then Nominatim."""
import logging
import time

log = logging.getLogger(__name__)

MANUAL_COORDS = {
    "La Marsa|La Marsa":                  (36.8765, 10.3249),
    "Les Berges Du Lac 2|La Marsa":       (36.8360, 10.2300),
    "Les Berges Du Lac|La Marsa":         (36.8320, 10.2250),
    "Berges du Lac 2|La Marsa":           (36.8360, 10.2300),
    "Berges du Lac|La Marsa":             (36.8320, 10.2250),
    "Ain Zaghouan Nord|La Marsa":         (36.8780, 10.3050),
    "Ain Zaghouan|La Marsa":              (36.8720, 10.2980),
    "Les Jardins de Carthage|Le Kram":    (36.8480, 10.3050),
    "Jardins de Carthage|Le Kram":        (36.8480, 10.3050),
    "Cité el Ghazela|Raoued":             (36.9010, 10.1960),
    "Riadh al Andalous|Ariana Ville":     (36.8830, 10.1720),
    "Cité Ennasr 1|Ariana Ville":         (36.8900, 10.1850),
    "Cité Ennasr 2|Ariana Ville":         (36.8850, 10.1900),
    "El Menzah 7|Ariana Ville":           (36.8720, 10.1990),
    "El Menzah 9|Ariana Ville":           (36.8760, 10.2050),
    "El Menzah 6|Ariana Ville":           (36.8680, 10.2010),
    "Sahloul|Sahloul":                    (35.8474, 10.5796),
    "Sousse Corniche|Sousse Ville":       (35.8350, 10.6330),
    "Sousse Corniche|Sousse Corniche":    (35.8350, 10.6330),
    "Sousse Medina|Sousse Ville":         (35.8280, 10.6390),
    "Sousse Riadh|Sousse Riadh":          (35.8050, 10.5960),
    "Sousse Jaouhara|Sousse Jaouhara":    (35.8168, 10.5912),
    "Chatt Meriem|Sousse Ville":          (35.9050, 10.5350),
    "Hammam Sousse|Hammam Sousse":        (35.8600, 10.5920),
    "Hammam Sousse Ghrabi|Hammam Sousse Ghrabi": (35.856, 10.588),
    "Bouhssina|Sousse Ville":             (35.8100, 10.6050),
    "Sidi El Mahrsi|Nabeul":              (36.5050, 10.6800),
    "Cité El Wafa|Nabeul":                (36.4600, 10.7350),
    "Hergla|Hergla":                      (36.0600, 10.4500),
    "Mrezga|Nabeul":                      (36.3800, 10.6000),
    "Aouina|La Marsa":                    (36.8479, 10.2612),
    "La Soukra|La Soukra":                (36.8750, 10.2454),
    "Chotrana 3|La Soukra":               (36.8812, 10.2118),
    "Sidi Bousaid|Carthage":              (36.8697, 10.3411),
    "Gammart|La Marsa":                   (36.9010, 10.3020),
    "Menzel Jemil|Menzel Jemil":          (37.2393,  9.9130),
    "Boumhel|Boumhel Bassatine":          (36.7350, 10.2800),
    "Bou Mhel|Boumhel Bassatine":         (36.7350, 10.2800),
    "Ezzahra|Ezzahra":                    (36.7405, 10.3029),
}


def _nominatim(query):
    from geopy.geocoders import Nominatim

    time.sleep(1.1)  # usage policy: at most one request per second
    location = Nominatim(user_agent="tunisia_realestate_ml", timeout=10).geocode(
        query, country_codes="tn")
    return (location.latitude, location.longitude) if location else None


def locate(row, geocoder=_nominatim):
    """Return (lat, lon, source) for one record."""
    if row.get("lat") and row.get("lon"):
        return row["lat"], row["lon"], "ad page"
    neighborhood, city = row.get("Neighborhood"), row.get("City")
    manual = MANUAL_COORDS.get(f"{neighborhood}|{city}")
    if manual:
        return manual[0], manual[1], "manual table"
    for query in (f"{neighborhood}, {city}, Tunisia", f"{city}, Tunisia"):
        try:
            found = geocoder(query)
        except Exception as exc:  # a geocoder outage must not lose the ad
            log.warning("geocoding failed for %s: %s", query, exc)
            continue
        if found:
            return found[0], found[1], "nominatim"
    return None, None, "not found"


def enrich(rows, geocoder=_nominatim):
    for row in rows:
        row["lat"], row["lon"], source = locate(row, geocoder)
        log.info("geo %s | %s -> (%s, %s) from %s", row.get("Neighborhood"), row.get("City"),
                 row["lat"], row["lon"], source)
    return rows
