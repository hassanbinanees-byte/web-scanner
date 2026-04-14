"""
Filter engine for scraped products.

Usage:
    from filters import filter_products

    results = filter_products(
        products,
        colour="maroon",
        fabric="lawn",
        min_price=1000,
        max_price=5000,
    )

Each product dict is expected to have the keys produced by the scrapers:
    product_name, price, colour, fabric, image_url, product_url
"""

import re
from difflib import SequenceMatcher

# ── Colour family map ─────────────────────────────────────────────────────────
#
# Each family contains synonyms and near-equivalents so that a user querying
# "maroon" also matches products labelled "dark red", "wine", "burgundy", etc.
# A colour can belong to more than one family (e.g. "peach" in both pink/orange).

_COLOUR_FAMILIES: dict[str, set[str]] = {
    "red": {
        "red", "maroon", "dark red", "crimson", "scarlet", "burgundy",
        "wine", "rust", "brick", "cherry", "blood red", "garnet", "carmine",
    },
    "blue": {
        "blue", "navy", "navy blue", "royal blue", "sky blue", "light blue",
        "dark blue", "cobalt", "denim", "powder blue", "baby blue", "azure",
        "electric blue",
    },
    "green": {
        "green", "olive", "dark green", "light green", "mint", "emerald",
        "forest green", "sage", "hunter green", "bottle green", "lime green",
        "lime", "sea green",
    },
    "pink": {
        "pink", "light pink", "hot pink", "blush", "rose", "dusty pink",
        "baby pink", "bubblegum", "flamingo", "peach", "salmon", "fuchsia",
    },
    "purple": {
        "purple", "violet", "lavender", "lilac", "mauve", "plum",
        "grape", "amethyst", "eggplant", "aubergine", "orchid", "magenta",
    },
    "yellow": {
        "yellow", "mustard", "lemon", "butter", "canary", "golden yellow",
        "sunflower",
    },
    "orange": {
        "orange", "coral", "apricot", "tangerine", "amber", "burnt orange",
        "terracotta", "peach", "salmon",
    },
    "white": {
        "white", "off white", "off-white", "ivory", "cream", "eggshell",
        "snow", "pearl",
    },
    "black": {
        "black", "jet black", "ebony", "onyx",
    },
    "grey": {
        "grey", "gray", "charcoal", "silver", "ash", "ash grey",
        "slate", "steel grey",
    },
    "brown": {
        "brown", "tan", "camel", "chocolate", "coffee", "mocha",
        "walnut", "toffee", "taupe",
    },
    "beige": {
        "beige", "sand", "stone", "nude", "oatmeal", "taupe",
        "khaki", "cream", "off white",
    },
    "gold": {
        "gold", "golden", "mustard",
    },
    "teal": {
        "teal", "turquoise", "aqua", "cyan",
    },
    "multi": {
        "multi", "multicolour", "multicolor", "multi-color",
        "multi-colour", "printed", "mixed",
    },
}

# Reverse map: normalised colour term → frozenset of families it belongs to
_COLOUR_TO_FAMILIES: dict[str, frozenset[str]] = {}
for _family, _members in _COLOUR_FAMILIES.items():
    for _m in _members:
        _key = _m.lower()
        if _key in _COLOUR_TO_FAMILIES:
            _COLOUR_TO_FAMILIES[_key] = frozenset(_COLOUR_TO_FAMILIES[_key] | {_family})
        else:
            _COLOUR_TO_FAMILIES[_key] = frozenset({_family})

# ── Fabric normalisation map ──────────────────────────────────────────────────
#
# Handles common variant spellings so "wash n wear" / "wash-n-wear" / "wash &
# wear" all normalise to the same token before comparison.

_FABRIC_ALIASES: dict[str, str] = {
    "wash n wear":  "wash and wear",
    "wash-n-wear":  "wash and wear",
    "wash & wear":  "wash and wear",
    "raw silk":     "rawsilk",
    "khaddar":      "khaddar",
    "khadar":       "khaddar",
}

# ── Internal helpers ──────────────────────────────────────────────────────────

def _normalise(text: str) -> str:
    """Lowercase, collapse whitespace, strip punctuation noise."""
    return re.sub(r"\s+", " ", text.lower().strip())


def _similarity(a: str, b: str) -> float:
    """Return SequenceMatcher ratio between two normalised strings."""
    return SequenceMatcher(None, a, b).ratio()


def _families_of(colour_str: str) -> frozenset[str]:
    """
    Return all colour families that a colour string belongs to.
    First checks the exact normalised key; if not found, tries each token.
    """
    norm = _normalise(colour_str)
    if norm in _COLOUR_TO_FAMILIES:
        return _COLOUR_TO_FAMILIES[norm]
    # Try individual words (handles "Dark Navy Blue" → check "navy", "blue")
    families: set[str] = set()
    for token in norm.split():
        families |= _COLOUR_TO_FAMILIES.get(token, frozenset())
    return frozenset(families)


def _colours_match(query: str, product_colour: str | None, fuzzy_threshold: float = 0.82) -> bool:
    """
    Return True when query colour matches the product colour via:
      1. Exact match          – "navy" == "navy"
      2. Family match         – "maroon" and "dark red" both belong to "red"
      3. Substring match      – "blue" in "dark navy blue"
      4. Fuzzy string match   – SequenceMatcher ratio ≥ fuzzy_threshold
    """
    if not product_colour:
        return False

    q = _normalise(query)
    p = _normalise(product_colour)

    # 1. Exact
    if q == p:
        return True

    # 2. Shared colour family
    q_families = _families_of(q)
    p_families = _families_of(p)
    if q_families and p_families and (q_families & p_families):
        return True

    # 3. Substring (handles "blue" matching "navy blue", "dark blue")
    if q in p or p in q:
        return True

    # 4. Fuzzy fallback (catches typos like "burgandy" → "burgundy")
    if _similarity(q, p) >= fuzzy_threshold:
        return True

    return False


def _normalise_fabric(text: str) -> str:
    """Normalise a fabric string, applying known alias substitutions."""
    norm = _normalise(text)
    return _FABRIC_ALIASES.get(norm, norm)


def _fabrics_match(query: str, product_fabric: str | None, fuzzy_threshold: float = 0.75) -> bool:
    """
    Return True when the query fabric matches the product fabric via:
      1. Exact match          – "lawn" == "lawn"
      2. Substring match      – "linen" in "70% rayon 30% linen"
      3. Fuzzy string match   – ratio ≥ fuzzy_threshold
    """
    if not product_fabric:
        return False

    q = _normalise_fabric(query)
    p = _normalise_fabric(product_fabric)

    # 1. Exact
    if q == p:
        return True

    # 2. Substring (user types "linen"; product has "70% rayon 30% linen")
    if q in p or p in q:
        return True

    # 3. Fuzzy
    if _similarity(q, p) >= fuzzy_threshold:
        return True

    return False


# ── Public API ────────────────────────────────────────────────────────────────

# ── Shoe type keyword map ─────────────────────────────────────────────────────

_SHOE_TYPE_KEYWORDS: dict[str, list[str]] = {
    "track":    ["track", "running", "sport", "athletic", "court", "football", "cricket"],
    "joggers":  ["jogger", "sneaker", "trainer", "casual", "canvas", "plimsoll", "lace up"],
    "slippers": ["slipper", "flip flop", "flipflop", "flip-flop", "mule", "sandal",
                 "khussa", "chappal", "slide", "clog"],
    "leather":  ["leather", "formal", "oxford", "loafer", "derby", "brogue",
                 "monk", "boot", "moccasin", "patent"],
}


def _shoe_type_matches(query: str, product: dict) -> bool:
    """Return True when a product's name or fabric/type contains shoe-type keywords."""
    keywords = _SHOE_TYPE_KEYWORDS.get(query.lower(), [query.lower()])
    haystack = " ".join([
        (product.get("product_name") or "").lower(),
        (product.get("fabric") or "").lower(),        # shoe scrapers store product_type here
    ])
    return any(kw in haystack for kw in keywords)


def _shoe_size_matches(query: str, product: dict) -> bool:
    """Return True when query size appears in the product's available sizes list."""
    sizes = product.get("sizes") or []
    if not sizes:
        return True   # no size data — don't exclude the product
    q = query.strip().lower()
    return any(q in s.lower() for s in sizes)


# ── Public API ────────────────────────────────────────────────────────────────

def filter_products(
    products: list[dict],
    colour: str | None = None,
    fabric: str | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    gender: str | None = None,
    shoe_size: str | None = None,
    shoe_type: str | None = None,
    toy_search: str | None = None,
) -> list[dict]:
    """
    Filter a list of scraped product dicts and return matches sorted by price.

    Parameters
    ----------
    products   : list of product dicts from any scraper module
    colour     : colour string to match (fuzzy-matched against product colour)
    fabric     : fabric type to match (substring + fuzzy)
    min_price  : lower bound for price (inclusive); None = no lower bound
    max_price  : upper bound for price (inclusive); None = no upper bound
    gender     : 'women' | 'men' | 'kids' | None (None = all genders)
    shoe_size  : size string to match inside product sizes list (e.g. "7", "UK 8")
    shoe_type  : shoe category key – 'track' | 'joggers' | 'slippers' | 'leather'

    Returns
    -------
    List of matching product dicts sorted by price ascending.
    Products with price=None are placed at the end.
    """
    matched = []

    for product in products:
        price = product.get("price")

        # ── Price range filter ────────────────────────────────────────────
        if min_price is not None and (price is None or price < min_price):
            continue
        if max_price is not None and (price is None or price > max_price):
            continue

        # ── Colour filter ─────────────────────────────────────────────────
        if colour and not _colours_match(colour, product.get("colour")):
            continue

        # ── Fabric filter (clothing) ──────────────────────────────────────
        if fabric and not _fabrics_match(fabric, product.get("fabric")):
            continue

        # ── Gender filter ─────────────────────────────────────────────────
        if gender:
            product_gender = (product.get("gender") or "women").lower()
            if gender.lower() != product_gender:
                continue

        # ── Shoe size filter ──────────────────────────────────────────────
        if shoe_size and not _shoe_size_matches(shoe_size, product):
            continue

        # ── Shoe type filter ──────────────────────────────────────────────
        if shoe_type and not _shoe_type_matches(shoe_type, product):
            continue

        # ── Toy keyword search ────────────────────────────────────────────
        if toy_search:
            haystack = (product.get("product_name") or "").lower()
            keywords = toy_search.lower().split()
            if not all(kw in haystack for kw in keywords):
                continue

        matched.append(product)

    # Sort by price ascending; push None-price products to the end
    return sorted(matched, key=lambda p: (p.get("price") is None, p.get("price") or 0))


def colour_families() -> dict[str, list[str]]:
    """Return the colour family map (useful for building UI dropdowns)."""
    return {family: sorted(members) for family, members in _COLOUR_FAMILIES.items()}
