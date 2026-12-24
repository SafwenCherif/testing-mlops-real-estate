"""Step 1: scrape, geocode and load new ads.  Usage: python data/collect_data.py [--demo]"""
import sys

from realestate.cli import main

main(["scrape", *sys.argv[1:]])
