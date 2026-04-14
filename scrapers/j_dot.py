"""
J. (Junaid Jamshed) — junaidjamshed.com — Shopify store
=========================================================
Uses the Shopify /products.json API.
J. carries both women's (lawn, pret, formal) and men's (kurtas, shalwar kameez)
collections; gender is inferred from product tags and product_type.

Confirmed option structure:
  options[name="Color"] / options[name="Colour"] → colour
  options[name="Size"]                           → size

Fabric extracted from body_html labels, product_type, or keyword scan.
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

BASE_URL = "https://www.junaidjamshed.com"


def _colour(product):
    val = shopify_option_value(product, "color", "colour")
    if val:
        return val
    val = extract_from_html(product.get("body_html", ""), "color", "colour")
    if val:
        return val
    return extract_keyword(product.get("title", ""), COLOUR_KEYWORDS)


def _fabric(product):
    val = shopify_option_value(product, "fabric", "material")
    if val:
        return val
    val = extract_from_html(product.get("body_html", ""), "fabric", "material", "composition")
    if val:
        return val
    pt = product.get("product_type", "")
    fabric_from_type = extract_keyword(pt, FABRIC_KEYWORDS)
    if fabric_from_type:
        return fabric_from_type
    combined = " ".join([product.get("title", "")] + product.get("tags", []))
    return extract_keyword(combined, FABRIC_KEYWORDS)


def scrape(max_pages=10):
    """
    Scrape all products from Junaid Jamshed.

    Returns a list of dicts:
        product_name, price, colour, fabric, gender, image_url, product_url
    """
    results = []
    for p in shopify_scrape(BASE_URL, "J.", max_pages=max_pages):
        variants = p.get("variants", [])
        images   = p.get("images", [])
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
