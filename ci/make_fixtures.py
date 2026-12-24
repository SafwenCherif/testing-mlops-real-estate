"""Build the small committed test data from the real files (run once, by hand).

    python ci/make_fixtures.py data/history.csv path/to/saved_ad.html
"""
import sys
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

from realestate.etl import conform

out = Path("tests/fixtures")
sample = conform(pd.read_csv(sys.argv[1], encoding="utf-8-sig")).sample(300, random_state=42)
sample.to_csv(out / "sample.csv", index=False)

# Keep only the blocks the parser reads: no phone number, description contact or token.
soup = BeautifulSoup(Path(sys.argv[2]).read_text(encoding="utf-8"), "html.parser")
blocks = [soup.find("h3", class_="orangeTit"), soup.find("div", class_="adDetails"),
          soup.find("h3", class_="greyTit"), soup.find("h1", class_="searchTitle")]
blocks += soup.find_all("div", class_="adMainFeature") + soup.find_all("div", class_="adFeature")
blocks += [soup.find("input", id="latField"), soup.find("input", id="lngField")]
html = "\n".join(str(b) for b in blocks)
html += '\n<div class="blockProp"><p>Appartement haut standing avec place de parking.</p></div>\n'
(out / "ad.html").write_text(html, encoding="utf-8")
