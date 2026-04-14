"""
Saya (saya.pk) — Shopify store
================================
Uses the Shopify /products.json API (the intended programmatic interface).
BeautifulSoup is used to strip HTML from body_html descriptions.

Confirmed option structure (live-verified):
  options[name="Color"]  → colour value (e.g. "Blue")
  options[name="Size"]   → size
  options[name="Fabric"] → fabric (e.g. "Scuba", "Wash N Wear", "Jacquard")

Fallbacks (products that omit structured options):
  1. Parse colour/fabric keywords from body_html description
  2. Scan product tags (Saya tags colour as "ColorName=DARK GREEN | ...")
"""

from .base import (
    shopify_scrape,
    shopify_option_value,
    extract_from_html,
    extract_keyword,
    extract_gender,
    COLOUR_KEYWORDS,
    FABRIC_KEYWORDS,
    parse_price,
)

BASE_URL = "https://www.saya.pk"


def _colour(product):
    # 1. Structured option
    val = shopify_option_value(product, "color", "colour")
    if val:
        return val
    # 2. Tag with "ColorName=" prefix
    for tag in product.get("tags", []):
        if tag.lower().startswith("colorname="):
            return tag.split("=", 1)[1].split("|")[0].strip()
    # 3. body_html label
    val = extract_from_html(product.get("body_html", ""), "color", "colour")
    if val:
        return val
    # 4. keyword scan on title
    return extract_keyword(product.get("title", ""), COLOUR_KEYWORDS)


def _fabric(product):
    # 1. Structured option
    val = shopify_option_value(product, "fabric", "material")
    if val:
        return val
    # 2. body_html label
    val = extract_from_html(product.get("body_html", ""), "fabric", "material")
    if val:
        return val
    # 3. keyword scan on title + tags
    combined = " ".join([product.get("title", "")] + product.get("tags", []))
    return extract_keyword(combined, FABRIC_KEYWORDS)


def scrape(max_pages=10):
    """
    Scrape all products from Saya.pk.

    Returns a list of dicts with keys:
        product_name, price, colour, fabric, image_url, product_url
    """
    results = []
    for p in shopify_scrape(BASE_URL, "Saya", max_pages=max_pages):
        variants = p.get("variants", [])
        images = p.get("images", [])
        results.append({
            "product_name": p.get("title", "").strip(),
            "price":        parse_price(variants[0]["price"]) if variants else None,
            "colour":       _colour(p),
            "fabric":       _fabric(p),
            "gender":       extract_gender(p, default="women"),
            "image_url":    images[0]["src"] if images else None,
            "product_url":  f"{BASE_URL}/products/{p['handle']}",
        })
    return results


if __name__ == "__main__":
    import json
    print(json.dumps(scrape(max_pages=1)[:3], indent=2))
