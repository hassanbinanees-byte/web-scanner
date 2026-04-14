import re
import time
import requests
from bs4 import BeautifulSoup

# ── HTTP session ────────────────────────────────────────────────────────────

# NOTE: "br" (brotli) is intentionally excluded from Accept-Encoding.
# requests does not support brotli without an extra package, and including
# "br" causes some servers to send brotli-encoded bodies that cannot be
# decoded, resulting in empty/garbled responses.
_BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate",
    "Connection": "keep-alive",
}

_HTML_ACCEPT = "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
_JSON_ACCEPT = "application/json, */*;q=0.5"


def make_session(accept=_HTML_ACCEPT):
    session = requests.Session()
    session.headers.update({**_BROWSER_HEADERS, "Accept": accept})
    return session


# ── HTTP helpers ─────────────────────────────────────────────────────────────

def _get(session, url, params=None, retries=3, delay=1.5):
    for attempt in range(retries):
        try:
            resp = session.get(url, params=params, timeout=15)
            resp.raise_for_status()
            return resp
        except requests.RequestException as exc:
            if attempt < retries - 1:
                time.sleep(delay * (attempt + 1))
            else:
                raise exc


def get_soup(session, url, params=None, retries=3, delay=1.5):
    resp = _get(session, url, params=params, retries=retries, delay=delay)
    return BeautifulSoup(resp.text, "html.parser")


def get_json(session, url, params=None, retries=3, delay=1.5):
    resp = _get(session, url, params=params, retries=retries, delay=delay)
    return resp.json()


# ── Data helpers ─────────────────────────────────────────────────────────────

def parse_price(text):
    """Strip currency symbols / commas and return a float, or None."""
    if not text:
        return None
    cleaned = re.sub(r"[^\d.]", "", str(text).replace(",", ""))
    try:
        return float(cleaned) if cleaned else None
    except ValueError:
        return None


# Fabric keywords used across multiple scrapers
FABRIC_KEYWORDS = [
    "lawn", "cambric", "chiffon", "cotton", "linen", "silk", "satin",
    "jacquard", "georgette", "karandi", "khaddar", "organza", "viscose",
    "polyester", "crepe", "voile", "net", "wash n wear", "wash-n-wear",
    "scuba", "katan", "raw silk", "brocade", "denim", "fleece", "velvet",
    "rayon", "nylon", "wool", "tweed", "poplin", "dobby",
]

# Colour keywords used across multiple scrapers
COLOUR_KEYWORDS = [
    "red", "blue", "green", "yellow", "pink", "purple", "orange", "white",
    "black", "grey", "gray", "brown", "navy", "beige", "cream", "maroon",
    "teal", "gold", "silver", "coral", "turquoise", "olive", "khaki",
    "lilac", "mint", "peach", "magenta", "cyan", "indigo", "violet",
    "multi", "multicolour", "multicolor", "dark green",
    "light blue", "off white", "off-white", "rust", "mustard", "charcoal",
]


def extract_keyword(text, keywords):
    """Return the first keyword found in text (case-insensitive), or None."""
    if not text:
        return None
    lower = text.lower()
    # Sort by length descending so multi-word matches win (e.g. "dark green" > "green")
    for kw in sorted(keywords, key=len, reverse=True):
        if kw in lower:
            return kw.title()
    return None


def extract_from_html(body_html, *labels):
    """
    Search for labelled values in product description HTML.
    Handles patterns like 'Color: Beige', 'Fabric - Lawn', 'Material: Cotton'.
    Returns the first match across all supplied labels.
    """
    if not body_html:
        return None
    text = BeautifulSoup(body_html, "html.parser").get_text(" ")
    for label in labels:
        pattern = rf"{re.escape(label)}\s*[:\-]\s*([^\n\r<|,]+)"
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1).strip().strip('"\'')
    return None


# ── Gender helpers ────────────────────────────────────────────────────────────

_GENDER_WOMEN = frozenset({
    "women", "woman", "ladies", "lady", "female", "girls", "girl",
    "women's", "womens", "ladies'",
})
_GENDER_MEN = frozenset({
    "men", "man", "gents", "male", "boys", "boy",
    "men's", "mens", "gentlemen",
})
_GENDER_KIDS = frozenset({
    "kids", "kid", "children", "child", "baby", "babies",
    "junior", "toddler", "infant",
})


def infer_gender_text(text: str, default: str = "women") -> str:
    """Infer gender from a plain text string (product name, alt text, etc.)."""
    if not text:
        return default
    t = text.lower()
    if any(w in t for w in _GENDER_KIDS):
        return "kids"
    has_men   = any(w in t for w in _GENDER_MEN)
    has_women = any(w in t for w in _GENDER_WOMEN)
    if has_men and not has_women:
        return "men"
    return "women" if has_women else default


def extract_gender(product: dict, default: str = "women") -> str:
    """
    Infer gender from a Shopify product dict (tags + type + title).
    Returns 'women', 'men', or 'kids'.  Defaults to *default* (usually 'women').
    """
    tags  = " ".join(t.lower() for t in product.get("tags", []))
    ptype = (product.get("product_type") or "").lower()
    title = (product.get("title")        or "").lower()
    text  = f"{tags} {ptype} {title}"

    # Kids wins over everything else
    if any(w in text for w in _GENDER_KIDS):
        return "kids"

    has_men   = any(w in text for w in _GENDER_MEN)
    has_women = any(w in text for w in _GENDER_WOMEN)

    if has_men and not has_women:
        return "men"
    if has_women:
        return "women"

    return default


# ── Shopify generic scraper ──────────────────────────────────────────────────

def shopify_scrape(base_url, label, max_pages=10, delay=1.0):
    """
    Fetch all products from a Shopify store's /products.json endpoint.
    Returns a list of raw Shopify product dicts.
    """
    session = make_session(accept=_JSON_ACCEPT)
    products = []
    for page in range(1, max_pages + 1):
        data = get_json(
            session,
            f"{base_url}/products.json",
            params={"limit": 250, "page": page},
        )
        batch = data.get("products", [])
        if not batch:
            break
        products.extend(batch)
        print(f"[{label}] page {page}: {len(batch)} products")
        time.sleep(delay)
    return products


def shopify_option_value(product, *option_names):
    """
    Return the first value for a named Shopify option (case-insensitive).
    Accepts multiple name aliases and returns the first match.
    """
    lower_names = [n.lower() for n in option_names]
    for opt in product.get("options", []):
        if opt["name"].lower() in lower_names:
            vals = opt.get("values", [])
            return vals[0] if vals else None
    return None


def shopify_sizes(product) -> list[str]:
    """
    Extract all available size values from a Shopify product dict.
    Looks for an option named 'size', 'shoe size', 'uk size', or 'eu size'.
    Returns a list of size strings (may be empty if no size option found).
    """
    size_names = {"size", "shoe size", "uk size", "eu size", "us size"}
    for opt in product.get("options", []):
        if opt["name"].lower() in size_names:
            return [str(v) for v in opt.get("values", [])]
    return []
