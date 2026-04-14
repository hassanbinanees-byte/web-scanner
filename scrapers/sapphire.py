"""
Sapphire (pk.sapphireonline.pk) — Salesforce Commerce Cloud
=============================================================
NOTE: The domain specified by the user (sapphirepk.com) is a parked GoDaddy
page. The live Sapphire Pakistan store is at pk.sapphireonline.pk.
HTML scraped with requests + BeautifulSoup.

Live-verified HTML selectors
─────────────────────────────
  Product tile:   div.product-tile
  Name:           .tile-body .pdp-link a  (link text = product name)
  Price:          .price .value.cc-price  → [content] attr is numeric
  Image:          img.tile-image          → [data-src] (lazy-loaded)
  Product URL:    .tile-body .pdp-link a  → [href] (relative)
  Colour + Fabric: img.tile-image [alt] text contains both, e.g.
                   "Women's Unstitched Lawn Embroidered Orange 3 Piece Suit"
                   → fabric = "Lawn", colour = "Orange"

Pagination
──────────
  ?page=N  (12 tiles per page)
"""

import time

from .base import (
    make_session,
    get_soup,
    parse_price,
    extract_keyword,
    infer_gender_text,
    COLOUR_KEYWORDS,
    FABRIC_KEYWORDS,
)

BASE_URL = "https://pk.sapphireonline.pk"
PAGE_SIZE = 12

COLLECTION_PATHS = [
    "/collections/ready-to-wear",
    "/collections/unstitched",
    "/collections/woman",
]


def _parse_tile(tile):
    """Return a product dict from a single .product-tile element."""
    # Name + URL
    link = tile.select_one(".tile-body .pdp-link a")
    name = link.get_text(strip=True) if link else None
    href = link.get("href") if link else None
    product_url = (BASE_URL + href) if href and href.startswith("/") else href

    # Price: [content] attr is the clean numeric string
    price_el = tile.select_one(".price .value.cc-price")
    price = parse_price(price_el.get("content") or price_el.get_text()) if price_el else None

    # Image: lazy-loaded → real URL is in data-src
    img = tile.select_one("img.tile-image")
    image_url = img.get("data-src") if img else None

    # Colour + Fabric from the img alt text, which Sapphire populates with a
    # rich product description, e.g.
    # "Women's Unstitched Lawn Embroidered Orange 3 Piece Suit"
    alt = img.get("alt", "") if img else ""
    colour = extract_keyword(alt or name, COLOUR_KEYWORDS)
    fabric = extract_keyword(alt or name, FABRIC_KEYWORDS)

    return {
        "product_name": name,
        "price":        price,
        "colour":       colour,
        "fabric":       fabric,
        "gender":       infer_gender_text(alt or name, default="women"),
        "image_url":    image_url,
        "product_url":  product_url,
    }


def _scrape_collection(session, path, max_pages=50):
    """Paginate through one Sapphire collection and yield product dicts."""
    results = []
    for page in range(1, max_pages + 1):
        params = {"page": page} if page > 1 else {}
        soup = get_soup(session, BASE_URL + path, params=params)
        tiles = soup.select(".product-tile")
        if not tiles:
            break
        for tile in tiles:
            p = _parse_tile(tile)
            if p["product_name"]:
                results.append(p)
        print(f"[Sapphire] {path} page {page}: {len(tiles)} tiles")
        if len(tiles) < PAGE_SIZE:
            break
        time.sleep(1.2)
    return results


def scrape(max_pages=50):
    """
    Scrape products from Sapphire Pakistan.

    Returns a list of dicts:
        product_name, price, colour, fabric, image_url, product_url
    """
    session = make_session()
    all_results = []
    seen = set()

    for path in COLLECTION_PATHS:
        try:
            products = _scrape_collection(session, path, max_pages=max_pages)
            for p in products:
                if p["product_url"] and p["product_url"] not in seen:
                    seen.add(p["product_url"])
                    all_results.append(p)
        except Exception as exc:
            print(f"[Sapphire] Error on {path}: {exc}")

    return all_results


if __name__ == "__main__":
    import json
    print(json.dumps(scrape(max_pages_per_collection=1)[:3], indent=2))
