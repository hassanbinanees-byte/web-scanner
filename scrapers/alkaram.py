"""
Alkaram Studio (alkaramstudio.com) — Shopify store
====================================================
Uses the Shopify /products.json API.
BeautifulSoup is used to strip HTML from body_html descriptions.

Confirmed option structure (live-verified):
  Products look up options by *name*, not by position, because the option
  order varies by product type:
    - Shirts/dupattas:  Color (opt1), Fabric (opt2)
    - Trousers:         Color (opt1), Fabric (opt2)   [sometimes Size first]

  Always look up by name: options[name="Color"] and options[name="Fabric"].

Fallbacks:
  body_html labels, then keyword scan on title + tags.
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

BASE_URL = "https://alkaramstudio.com"


def _colour(product):
    # 1. Structured option by name (most reliable)
    val = shopify_option_value(product, "color", "colour")
    if val:
        return val
    # 2. body_html label
    val = extract_from_html(product.get("body_html", ""), "color", "colour")
    if val:
        return val
    # 3. keyword scan
    combined = " ".join([product.get("title", "")] + product.get("tags", []))
    return extract_keyword(combined, COLOUR_KEYWORDS)


def _fabric(product):
    # 1. Structured option by name
    val = shopify_option_value(product, "fabric", "material")
    if val:
        return val
    # 2. body_html label
    val = extract_from_html(product.get("body_html", ""), "fabric", "material")
    if val:
        return val
    # 3. keyword scan
    combined = " ".join([product.get("title", "")] + product.get("tags", []))
    return extract_keyword(combined, FABRIC_KEYWORDS)


def scrape(max_pages=10):
    """
    Scrape all products from Alkaram Studio.

    Returns a list of dicts:
        product_name, price, colour, fabric, image_url, product_url
    """
    results = []
    for p in shopify_scrape(BASE_URL, "Alkaram", max_pages=max_pages):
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
