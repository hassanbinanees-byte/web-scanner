"""
The Toy Factory — Shopify store
Uses the Shopify /products.json API.
"""

from .base import (
    shopify_scrape,
    shopify_option_value,
    extract_keyword,
    extract_gender,
    COLOUR_KEYWORDS,
    parse_price,
)

BASE_URL = "https://thetoyfactory.pk"


def _colour(product):
    val = shopify_option_value(product, "color", "colour")
    if val:
        return val
    return extract_keyword(product.get("title", ""), COLOUR_KEYWORDS)


def scrape(max_pages=10):
    results = []
    for p in shopify_scrape(BASE_URL, "The Toy Factory", max_pages=max_pages):
        variants = p.get("variants", [])
        images   = p.get("images", [])
        results.append({
            "product_name": p.get("title", "").strip(),
            "price":        parse_price(variants[0]["price"]) if variants else None,
            "colour":       _colour(p),
            "fabric":       p.get("product_type") or None,
            "gender":       extract_gender(p, default="kids"),
            "image_url":    images[0]["src"] if images else None,
            "product_url":  f"{BASE_URL}/products/{p['handle']}",
        })
    return results


if __name__ == "__main__":
    import json
    print(json.dumps(scrape(max_pages=1)[:3], indent=2))
