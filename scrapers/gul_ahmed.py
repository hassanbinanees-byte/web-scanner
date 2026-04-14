"""
Gul Ahmed (gulahmedshop.com) — Shopify store
=============================================
Uses the Shopify /products.json API.
BeautifulSoup strips HTML from body_html to extract colour and fabric,
as Gul Ahmed does not use structured variant options for these fields.

Confirmed option structure (live-verified):
  options[name="Women Sizes"]  → size only

Colour and fabric are embedded in body_html as labelled attributes, e.g.:
  "Color: Beige"
  "Fabric: 70% Rayon 30% Linen"
  "Material: Cotton"

Fallback: keyword scan on the product title and product_type field.
"""

from .base import (
    shopify_scrape,
    extract_from_html,
    extract_keyword,
    extract_gender,
    COLOUR_KEYWORDS,
    FABRIC_KEYWORDS,
    parse_price,
)

BASE_URL = "https://gulahmedshop.com"


def _colour(product):
    # 1. body_html labelled value
    val = extract_from_html(product.get("body_html", ""), "color", "colour")
    if val:
        return val
    # 2. keyword scan on title
    return extract_keyword(product.get("title", ""), COLOUR_KEYWORDS)


def _fabric(product):
    # 1. body_html labelled value
    val = extract_from_html(product.get("body_html", ""), "fabric", "material", "composition")
    if val:
        return val
    # 2. product_type field (often contains fabric, e.g. "Lawn", "Khaddar")
    pt = product.get("product_type", "")
    fabric_from_type = extract_keyword(pt, FABRIC_KEYWORDS)
    if fabric_from_type:
        return fabric_from_type
    # 3. keyword scan on title
    return extract_keyword(product.get("title", ""), FABRIC_KEYWORDS)


def scrape(max_pages=10):
    """
    Scrape all products from Gul Ahmed.

    Returns a list of dicts:
        product_name, price, colour, fabric, image_url, product_url
    """
    results = []
    for p in shopify_scrape(BASE_URL, "Gul Ahmed", max_pages=max_pages):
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
