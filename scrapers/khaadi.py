"""
Khaadi (pk.khaadi.com) — Salesforce Commerce Cloud
=====================================================
HTML scraped with requests + BeautifulSoup.
The Pakistan storefront lives at pk.khaadi.com (not www.khaadi.com).

Live-verified HTML selectors
─────────────────────────────
  Product tile:   div.product-tile  [data-productid]
  Name:           .pdp-link-heading  (h2 inside .pdp-link a)
  Price:          .price .value.cc-price  → [content] attr is numeric
  Image:          img.tile-image  → [src] attribute (server-side rendered)
  Product URL:    .pdp-link a  → [href] (relative, prefix with BASE_URL)
  Fabric:         .product-brand .text-truncate  → "Printed | Cambric"
                  second token after "|" is the fabric
  Colour:         NOT an explicit field; extracted as keyword from product name

Pagination
──────────
Each category loads 24 tiles. Subsequent pages are fetched from the SFCC
Search-UpdateGrid endpoint embedded in [data-grid-url] on the first page.
Pattern: /on/demandware.store/Sites-Khaadi_PK-Site/en_PK/Search-UpdateGrid
         ?cgid=<id>&start=<offset>&sz=24
"""

import re
import time

from bs4 import BeautifulSoup

from .base import make_session, get_soup, parse_price, extract_keyword, infer_gender_text, COLOUR_KEYWORDS

BASE_URL = "https://pk.khaadi.com"
PAGE_SIZE = 24

# Live-verified category paths → (url_path, cgid)
CATEGORIES = [
    ("/ready-to-wear/",            "003-Ready-To-Wear"),
    ("/fabrics/",                  "002-Fabrics"),
    ("/new-in/",                   "001-New-In"),
    ("/new-in/ready-to-wear/",     "001002-Ready-To-Wear"),
    ("/sale/ready-to-wear/",       "008002-Ready-To-Wear"),
    ("/sale/fabrics/",             "008001-Fabrics"),
]

_SFCC_GRID = (
    "/on/demandware.store/Sites-Khaadi_PK-Site/en_PK/Search-UpdateGrid"
)


def _parse_tile(tile):
    """Return a product dict from a single .product-tile element."""
    # Name
    heading = tile.select_one(".pdp-link-heading")
    name = heading.get_text(strip=True) if heading else None

    # Product URL
    link = tile.select_one(".pdp-link a")
    href = link.get("href") if link else None
    product_url = (BASE_URL + href) if href and href.startswith("/") else href

    # Price: [content] attribute is the clean numeric string
    price_el = tile.select_one(".price .value.cc-price")
    price = parse_price(price_el.get("content") or price_el.get_text()) if price_el else None

    # Image (server-rendered — src is populated, not lazy)
    img = tile.select_one("img.tile-image")
    image_url = img.get("src") if img else None

    # Fabric: ".product-brand .text-truncate" text is "PrintType | Fabric"
    brand_el = tile.select_one(".product-brand .text-truncate")
    fabric = None
    if brand_el:
        parts = brand_el.get_text(strip=True).split("|")
        fabric = parts[-1].strip() if len(parts) > 1 else None

    # Colour: embedded in product name (e.g. "Floral Blue Kurta" → "Blue")
    colour = extract_keyword(name, COLOUR_KEYWORDS)

    return {
        "product_name": name,
        "price":        price,
        "colour":       colour,
        "fabric":       fabric,
        "gender":       infer_gender_text(name, default="women"),
        "image_url":    image_url,
        "product_url":  product_url,
    }


def _scrape_category(session, path, cgid, max_pages=20):
    """Scrape all pages of one Khaadi category."""
    results = []

    # First page (full HTML)
    soup = get_soup(session, BASE_URL + path)
    tiles = soup.select(".product-tile")
    for tile in tiles:
        p = _parse_tile(tile)
        if p["product_name"]:
            results.append(p)
    print(f"[Khaadi] {path} page 1: {len(tiles)} tiles")

    # Subsequent pages via SFCC UpdateGrid (returns HTML fragments)
    for page in range(1, max_pages):
        start = page * PAGE_SIZE
        r = session.get(
            BASE_URL + _SFCC_GRID,
            params={"cgid": cgid, "start": start, "sz": PAGE_SIZE},
            timeout=15,
        )
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        tiles = soup.select(".product-tile")
        if not tiles:
            break
        for tile in tiles:
            p = _parse_tile(tile)
            if p["product_name"]:
                results.append(p)
        print(f"[Khaadi] {path} page {page + 1}: {len(tiles)} tiles")
        time.sleep(1.2)

    return results


def scrape(max_pages=20):
    """
    Scrape products across all Khaadi category pages.

    Returns a list of dicts:
        product_name, price, colour, fabric, image_url, product_url
    """
    session = make_session()
    all_results = []
    seen = set()

    for path, cgid in CATEGORIES:
        try:
            products = _scrape_category(session, path, cgid, max_pages=max_pages)
            for p in products:
                if p["product_url"] and p["product_url"] not in seen:
                    seen.add(p["product_url"])
                    all_results.append(p)
        except Exception as exc:
            print(f"[Khaadi] Error on {path}: {exc}")

    return all_results


if __name__ == "__main__":
    import json
    print(json.dumps(scrape(max_pages_per_category=1)[:3], indent=2))
