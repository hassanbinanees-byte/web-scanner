import logging
import os
import threading
import uuid
from datetime import datetime, timezone
from urllib.parse import urlparse

import json

# Load .env file if it exists (for local development)
_env_path = os.path.join(os.path.dirname(__file__), ".env")
if os.path.exists(_env_path):
    with open(_env_path) as _f:
        for _line in _f:
            _line = _line.strip()
            if _line and not _line.startswith("#") and "=" in _line:
                _key, _val = _line.split("=", 1)
                os.environ.setdefault(_key.strip(), _val.strip())

from flask import Flask, redirect, render_template, request, jsonify, url_for
from flask_login import LoginManager, login_required, current_user
from flask_mail import Mail

from extensions    import db
from filters       import filter_products
from order_handler import order_bp

# ── Background-scan job store ─────────────────────────────────────────────────
# Keyed by job_id (hex string).  Each value is a plain dict; mutations are
# protected by the per-job "lock" key so the coordinator/scraper threads and
# the /scan/status handler don't race.

_JOBS: dict = {}
_JOBS_LOCK = threading.Lock()

# ── App setup ─────────────────────────────────────────────────────────────────

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(
    app.instance_path, "app.db"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "webscaner-dev-secret-change-me")

# ── Email configuration ───────────────────────────────────────────────────────
# For Gmail: enable 2-FA, generate an App Password, then set these vars:
#   MAIL_USERNAME = your-gmail@gmail.com
#   MAIL_PASSWORD = your-16-char-app-password
#   ADMIN_EMAIL   = where you want login alerts (defaults to MAIL_USERNAME)
app.config["MAIL_SERVER"]   = os.environ.get("MAIL_SERVER",   "smtp.gmail.com")
app.config["MAIL_PORT"]     = int(os.environ.get("MAIL_PORT", "587"))
app.config["MAIL_USE_TLS"]  = True
app.config["MAIL_USERNAME"] = os.environ.get("MAIL_USERNAME", "")
app.config["MAIL_PASSWORD"] = os.environ.get("MAIL_PASSWORD", "")
app.config["ADMIN_EMAIL"]   = os.environ.get("ADMIN_EMAIL",   os.environ.get("MAIL_USERNAME", ""))

db.init_app(app)
mail = Mail(app)

# ── Flask-Login ───────────────────────────────────────────────────────────────
login_manager = LoginManager(app)
login_manager.login_view = "auth.login"
login_manager.login_message = ""   # suppress default flash message

@login_manager.user_loader
def load_user(user_id: str):
    from models import User
    return db.session.get(User, int(user_id))

from auth import auth_bp          # noqa: E402 (after app/db init)
app.register_blueprint(auth_bp)
app.register_blueprint(order_bp)

# ── Constants ─────────────────────────────────────────────────────────────────

# Scraper keys that are valid values for the "sites" parameter.
KNOWN_SITES = {
    # Fashion / clothing
    "saya", "khaadi", "gul_ahmed", "sapphire", "alkaram",
    "limelight", "j_dot", "edenrobe",
    # Footwear
    "bata", "stylo", "insignia", "ecs", "borjan",
    "ndure", "metro_shoes", "servis",
    # Toys
    "toynix", "toyzone", "onetoystore", "kidzmartpk", "khanaan",
    "toygenix", "thetoyfactory", "joystory", "planetjunior",
}

# Domains that /order is allowed to redirect to.
# Any URL whose netloc is NOT in this set is rejected with a 400,
# preventing open-redirect abuse.
ALLOWED_REDIRECT_DOMAINS = {
    "saya.pk", "www.saya.pk",
    "khaadi.com", "www.khaadi.com", "pk.khaadi.com",
    "gulahmedshop.com", "www.gulahmedshop.com",
    "sapphireonline.pk", "pk.sapphireonline.pk", "www.sapphireonline.pk",
    "alkaramstudio.com", "www.alkaramstudio.com",
    "limelight.pk", "www.limelight.pk",
    "junaidjamshed.com", "www.junaidjamshed.com",
    "edenrobe.com", "www.edenrobe.com",
    # Footwear
    "bata.com.pk", "www.bata.com.pk",
    "stylo.pk", "www.stylo.pk",
    "insignia.pk", "www.insignia.pk",
    "ecs.com.pk", "www.ecs.com.pk",
    "borjan.com.pk", "www.borjan.com.pk",
    "ndure.com", "www.ndure.com",
    "metroshoes.com.pk", "www.metroshoes.com.pk",
    "servis.pk", "www.servis.pk",
    # Toys
    "toynix.pk", "www.toynix.pk",
    "toyzone.pk", "www.toyzone.pk",
    "onetoystore.com", "www.onetoystore.com",
    "kidzmartpk.com", "www.kidzmartpk.com",
    "khanaan.pk", "www.khanaan.pk",
    "toygenix.com.pk", "www.toygenix.com.pk",
    "thetoyfactory.pk", "www.thetoyfactory.pk",
    "joystory.pk", "www.joystory.pk",
    "planetjunior.pk", "www.planetjunior.pk",
}

# Human-readable brand names and base URLs — used when creating ScanTarget rows.
SITE_META = {
    "saya":        {"name": "Saya",         "base_url": "https://www.saya.pk"},
    "khaadi":      {"name": "Khaadi",       "base_url": "https://pk.khaadi.com"},
    "gul_ahmed":   {"name": "Gul Ahmed",    "base_url": "https://gulahmedshop.com"},
    "sapphire":    {"name": "Sapphire",     "base_url": "https://pk.sapphireonline.pk"},
    "alkaram":     {"name": "Alkaram",      "base_url": "https://alkaramstudio.com"},
    "limelight":   {"name": "Limelight",    "base_url": "https://limelight.pk"},
    "j_dot":       {"name": "J.",           "base_url": "https://www.junaidjamshed.com"},
    "edenrobe":    {"name": "Edenrobe",     "base_url": "https://www.edenrobe.com"},
    "bata":        {"name": "Bata",         "base_url": "https://www.bata.com.pk"},
    "stylo":       {"name": "Stylo",        "base_url": "https://www.stylo.pk"},
    "insignia":    {"name": "Insignia",     "base_url": "https://www.insignia.pk"},
    "ecs":         {"name": "ECS",          "base_url": "https://www.ecs.com.pk"},
    "borjan":      {"name": "Borjan",       "base_url": "https://www.borjan.com.pk"},
    "ndure":       {"name": "Ndure",        "base_url": "https://www.ndure.com"},
    "metro_shoes": {"name": "Metro Shoes",  "base_url": "https://www.metroshoes.com.pk"},
    "servis":        {"name": "Servis",         "base_url": "https://www.servis.pk"},
    # Toys
    "toynix":        {"name": "Toynix",         "base_url": "https://toynix.pk"},
    "toyzone":       {"name": "ToyZone",        "base_url": "https://toyzone.pk"},
    "onetoystore":   {"name": "OneToyStore",    "base_url": "https://onetoystore.com"},
    "kidzmartpk":    {"name": "KidzMart",       "base_url": "https://kidzmartpk.com"},
    "khanaan":       {"name": "Khanaan",        "base_url": "https://khanaan.pk"},
    "toygenix":      {"name": "Toygenix",       "base_url": "https://toygenix.com.pk"},
    "thetoyfactory": {"name": "The Toy Factory", "base_url": "https://thetoyfactory.pk"},
    "joystory":      {"name": "Joy Story",      "base_url": "https://joystory.pk"},
    "planetjunior":  {"name": "Planet Junior",  "base_url": "https://planetjunior.pk"},
}

# ── Helpers ───────────────────────────────────────────────────────────────────

def _coerce_float(value):
    """Return float(value) or None if value is falsy / not numeric."""
    try:
        return float(value) if value not in (None, "", 0) else None
    except (TypeError, ValueError):
        return None


def _validate_redirect_url(url: str) -> bool:
    """Return True only when url is an https URL on a known clothing domain."""
    try:
        parsed = urlparse(url)
    except Exception:
        return False
    return (
        parsed.scheme in ("http", "https")
        and parsed.netloc.lower() in ALLOWED_REDIRECT_DOMAINS
        and bool(parsed.path)          # must have at least a "/" path
    )


def _get_or_create_target(site_key: str):
    """
    Look up the ScanTarget row for site_key; create it if it doesn't exist yet.
    Returns the ScanTarget instance, or None on failure.
    """
    from models import ScanTarget
    meta = SITE_META.get(site_key)
    if not meta:
        return None
    target = ScanTarget.query.filter_by(base_url=meta["base_url"]).first()
    if not target:
        target = ScanTarget(name=meta["name"], base_url=meta["base_url"])
        db.session.add(target)
        db.session.flush()   # assign .id without committing yet
    return target


def _persist_results(matched: list[dict], site_key: str) -> None:
    """
    Write matched ScanResult rows for site_key.
    Silently skips on any error so that DB failures never block the response.
    """
    from models import ScanResult
    try:
        target = _get_or_create_target(site_key)
        if not target:
            return
        for p in matched:
            if p.get("website_source_name") != site_key:
                continue
            row = ScanResult(
                product_name=p["product_name"][:300],
                price=p.get("price"),
                image_url=(p.get("image_url") or "")[:500],
                product_url=p["product_url"][:500],
                website_source=target.id,
                timestamp=datetime.now(timezone.utc),
            )
            db.session.add(row)
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        logger.warning("DB persist failed for %s: %s", site_key, exc)


# ── Background-scan helpers ───────────────────────────────────────────────────

def _run_scraper_thread(job: dict, site: str, scraper_fn) -> None:
    """Run one scraper and write results + status back into *job*."""
    with job["lock"]:
        job["site_status"][site] = "scanning"

    try:
        products = scraper_fn(max_pages=2)
        for p in products:
            p["website_source_name"] = site
        with job["lock"]:
            job["raw_products"].extend(products)
            job["site_status"][site] = "done"
            job["scanned"] += 1
        logger.info("Scraper done for %s: %d products", site, len(products))
    except Exception as exc:
        logger.error("Scraper failed for %s: %s", site, exc, exc_info=True)
        with job["lock"]:
            job["site_status"][site] = "error"
            job["site_errors"][site]  = str(exc)
            job["scanned"] += 1


def _run_scan_job(job: dict) -> None:
    """
    Coordinator thread: launches one thread per site, waits for all of them,
    then runs the filter pass and marks the job done.
    """
    from scrapers import SCRAPERS

    threads = []
    for site in job["sites"]:
        scraper = SCRAPERS.get(site)
        if not scraper:
            with job["lock"]:
                job["site_status"][site] = "error"
                job["site_errors"][site]  = "No scraper registered."
                job["scanned"] += 1
            continue
        t = threading.Thread(
            target=_run_scraper_thread,
            args=(job, site, scraper),
            daemon=True,
        )
        threads.append(t)
        t.start()

    for t in threads:
        t.join()

    # Filter
    try:
        matched = filter_products(
            job["raw_products"],
            colour=job["colour"],
            fabric=job["fabric"],
            min_price=job["min_price"],
            max_price=job["max_price"],
            gender=job["gender"],
            shoe_size=job["shoe_size"],
            shoe_type=job["shoe_type"],
            toy_search=job["toy_search"],
        )
    except Exception as exc:
        logger.error("Filter step failed for job %s: %s", job["job_id"], exc)
        matched = list(job["raw_products"])

    # Persist (best-effort, inside app context)
    with app.app_context():
        for site in job["sites"]:
            if site not in job["site_errors"]:
                _persist_results(matched, site)

    with job["lock"]:
        job["results"]      = matched
        job["result_count"] = len(matched)
        job["errors"]       = dict(job["site_errors"])
        job["status"]       = "done"

    logger.info("Job %s finished: %d results", job["job_id"], len(matched))


# ── Routes ────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    """Homepage — renders the search / filter UI."""
    return render_template("index.html", is_logged_in=current_user.is_authenticated)


@app.route("/results")
def results():
    """
    Results page shell.

    Reads filter parameters from the query string and passes them to the
    template; the page's JavaScript then calls POST /scan to fetch live data.

    Query params
    ────────────
    sites      one or more site keys, e.g. ?sites=saya&sites=khaadi
    colour     optional colour filter string
    fabric     optional fabric filter string
    min_price  optional lower price bound (PKR)
    max_price  optional upper price bound (PKR)
    """
    sites = request.args.getlist("sites")
    # Also accept comma-separated: ?sites=saya,khaadi
    if not sites:
        raw = request.args.get("sites", "")
        sites = [s.strip() for s in raw.split(",") if s.strip()]

    return render_template(
        "results.html",
        sites=sites,
        colour=request.args.get("colour") or None,
        fabric=request.args.get("fabric") or None,
        gender=request.args.get("gender") or None,
        shoe_size=request.args.get("shoe_size") or None,
        shoe_type=request.args.get("shoe_type") or None,
        toy_search=request.args.get("toy_search") or None,
        min_price=request.args.get("min_price") or None,
        max_price=request.args.get("max_price") or None,
        is_logged_in=current_user.is_authenticated,
    )


@app.route("/scan", methods=["POST"])
def scan():
    """
    Start a background scan job and return a job_id immediately.

    Request body (JSON)
    ───────────────────
    sites      list[str]   required — subset of KNOWN_SITES
    colour     str|null    optional colour filter
    fabric     str|null    optional fabric filter
    min_price  float|null  optional minimum price (PKR)
    max_price  float|null  optional maximum price (PKR)

    Response (JSON)
    ───────────────
    { "job_id": "<hex>", "total": <int> }

    Poll GET /scan/status/<job_id> for progress and final results.
    """
    body = request.get_json(force=True, silent=True) or {}

    # ── Validate sites ────────────────────────────────────────────────────
    sites = body.get("sites") or []
    if not isinstance(sites, list) or not sites:
        return jsonify({"error": "At least one site must be selected.", "code": "NO_SITES"}), 400

    unknown = [s for s in sites if s not in KNOWN_SITES]
    if unknown:
        return jsonify({
            "error": f"Unknown site(s): {', '.join(unknown)}",
            "code": "UNKNOWN_SITES",
        }), 400

    # ── Build job ─────────────────────────────────────────────────────────
    job_id = uuid.uuid4().hex
    job: dict = {
        "job_id":       job_id,
        "sites":        list(sites),
        "colour":       body.get("colour")    or None,
        "fabric":       body.get("fabric")    or None,
        "gender":       body.get("gender")    or None,
        "shoe_size":    body.get("shoe_size") or None,
        "shoe_type":    body.get("shoe_type") or None,
        "toy_search":   body.get("toy_search") or None,
        "min_price":    _coerce_float(body.get("min_price")),
        "max_price":    _coerce_float(body.get("max_price")),
        "status":       "running",            # running | done
        "site_status":  {s: "pending" for s in sites},
        "site_errors":  {},
        "raw_products": [],
        "results":      None,
        "result_count": 0,
        "errors":       {},
        "scanned":      0,
        "lock":         threading.Lock(),
    }

    with _JOBS_LOCK:
        _JOBS[job_id] = job

    # ── Launch coordinator thread ─────────────────────────────────────────
    threading.Thread(target=_run_scan_job, args=(job,), daemon=True).start()

    logger.info("Started scan job %s for sites: %s", job_id, sites)
    return jsonify({"job_id": job_id, "total": len(sites)})


@app.route("/scan/status/<job_id>")
def scan_status(job_id):
    """
    Return current progress for a scan job.

    Response while running
    ──────────────────────
    {
      "status":      "running",
      "total":       5,
      "scanned":     2,
      "site_status": { "saya": "done", "khaadi": "scanning", … }
    }

    Response when done
    ──────────────────
    {
      "status":       "done",
      "total":        5,
      "scanned":      5,
      "site_status":  { … },
      "result_count": 42,
      "results":      [ … ],
      "errors":       { … }
    }
    """
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)

    if not job:
        return jsonify({"error": "Job not found.", "code": "NOT_FOUND"}), 404

    with job["lock"]:
        resp: dict = {
            "status":      job["status"],
            "total":       len(job["sites"]),
            "scanned":     job["scanned"],
            "site_status": dict(job["site_status"]),
        }
        if job["status"] == "done":
            resp["result_count"] = job["result_count"]
            resp["results"]      = job["results"]
            resp["errors"]       = job["errors"]

    return jsonify(resp)


@app.route("/order")
def order():
    """
    Redirect the user to a product page on the original website.

    Query params
    ────────────
    url   The full product URL on the retailer's website.

    Security
    ────────
    Only URLs on ALLOWED_REDIRECT_DOMAINS are accepted.
    Any other value is rejected with HTTP 400 to prevent open-redirect abuse.

    Example
    ───────
    GET /order?url=https://alkaramstudio.com/products/some-suit-handle
    → 302  https://alkaramstudio.com/products/some-suit-handle
    """
    target_url = request.args.get("url", "").strip()

    if not target_url:
        return jsonify({"error": "Missing required parameter: url", "code": "MISSING_URL"}), 400

    if not _validate_redirect_url(target_url):
        logger.warning("Blocked redirect to disallowed URL: %s", target_url)
        return jsonify({
            "error": "Redirect target is not on an allowed domain.",
            "code": "DISALLOWED_DOMAIN",
            "allowed_domains": sorted(ALLOWED_REDIRECT_DOMAINS),
        }), 400

    logger.info("Redirecting to: %s", target_url)
    return redirect(target_url, code=302)


# ── Q/A Workshop ─────────────────────────────────────────────────────────────

@app.route("/qa")
@login_required
def qa():
    """Q/A Workshop page — ask questions about any brand."""
    brands = []
    for key, meta in SITE_META.items():
        brands.append({"key": key, "name": meta["name"]})
    return render_template("qa.html", brands=brands, is_logged_in=True)


GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")


@app.route("/qa/ask", methods=["POST"])
def qa_ask():
    """
    Proxy a user question to Groq and return the answer.

    Request body (JSON)
    ───────────────────
    brand      str   required — brand name (e.g. "Khaadi")
    question   str   required — the user's question
    """
    import requests as req

    body = request.get_json(force=True, silent=True) or {}
    brand    = (body.get("brand") or "").strip()
    question = (body.get("question") or "").strip()

    if not brand or not question:
        return jsonify({"error": "Both brand and question are required."}), 400

    try:
        r = req.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {GROQ_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": "llama-3.3-70b-versatile",
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            f"You are a helpful shopping assistant for the Pakistani brand '{brand}'. "
                            "Answer questions about the brand's products, collections, pricing, policies, "
                            "and anything else the user asks. Be concise and helpful. "
                            "If you don't know something specific, say so honestly."
                        ),
                    },
                    {"role": "user", "content": question},
                ],
                "max_tokens": 1024,
            },
            timeout=30,
        )
        data = r.json()
        if r.status_code == 200:
            answer = data["choices"][0]["message"]["content"]
            return jsonify({"answer": answer})
        error_msg = data.get("error", {}).get("message", "Unknown error")
        logger.error("Groq API error: %s", error_msg)
        return jsonify({"error": f"AI error: {error_msg}"}), 502
    except Exception as exc:
        logger.error("Q/A failed: %s", exc)
        return jsonify({"error": "Something went wrong. Please try again."}), 500


# ── Scan History ────────────────────────────────────────────────────────

@app.route("/history")
@login_required
def history():
    """Show the user's past scans."""
    from models import ScanHistory
    scans = (ScanHistory.query
             .filter_by(user_id=current_user.id)
             .order_by(ScanHistory.timestamp.desc())
             .limit(50)
             .all())
    return render_template("history.html", scans=scans,
                           site_meta=SITE_META, is_logged_in=True)


@app.route("/scan/save-history", methods=["POST"])
def save_scan_history():
    """Save a completed scan to history (called by results.js)."""
    if not current_user.is_authenticated:
        return jsonify({"ok": False}), 401
    from models import ScanHistory
    body = request.get_json(force=True, silent=True) or {}
    try:
        entry = ScanHistory(
            user_id=current_user.id,
            sites=json.dumps(body.get("sites", [])),
            colour=body.get("colour") or None,
            fabric=body.get("fabric") or None,
            gender=body.get("gender") or None,
            min_price=_coerce_float(body.get("min_price")),
            max_price=_coerce_float(body.get("max_price")),
            shoe_size=body.get("shoe_size") or None,
            shoe_type=body.get("shoe_type") or None,
            toy_search=body.get("toy_search") or None,
            result_count=body.get("result_count", 0),
        )
        db.session.add(entry)
        db.session.commit()
        return jsonify({"ok": True, "id": entry.id})
    except Exception as exc:
        db.session.rollback()
        logger.warning("Failed to save scan history: %s", exc)
        return jsonify({"ok": True, "id": None})


# ── Wishlist ────────────────────────────────────────────────────────────

@app.route("/wishlist")
@login_required
def wishlist():
    """Show saved products."""
    from models import WishlistItem
    items = (WishlistItem.query
             .filter_by(user_id=current_user.id)
             .order_by(WishlistItem.added_at.desc())
             .all())
    return render_template("wishlist.html", items=items,
                           site_meta=SITE_META, is_logged_in=True)


@app.route("/api/wishlist")
def api_wishlist():
    """Return list of wishlisted product URLs (for heart state in results)."""
    if not current_user.is_authenticated:
        return jsonify({"urls": []})
    from models import WishlistItem
    items = WishlistItem.query.filter_by(user_id=current_user.id).all()
    return jsonify({"urls": [i.product_url for i in items]})


@app.route("/wishlist/add", methods=["POST"])
@login_required
def wishlist_add():
    """Add a product to the wishlist."""
    from models import WishlistItem
    body = request.get_json(force=True, silent=True) or {}
    url = (body.get("product_url") or "").strip()
    if not url:
        return jsonify({"ok": False, "error": "Missing product_url"}), 400
    # Avoid duplicates
    existing = WishlistItem.query.filter_by(
        user_id=current_user.id, product_url=url).first()
    if existing:
        return jsonify({"ok": True, "id": existing.id})
    try:
        item = WishlistItem(
            user_id=current_user.id,
            product_name=(body.get("product_name") or "")[:300],
            price=_coerce_float(body.get("price")),
            image_url=(body.get("image_url") or "")[:500],
            product_url=url[:500],
            website_source=(body.get("website_source") or "")[:100],
        )
        db.session.add(item)
        db.session.commit()
        return jsonify({"ok": True, "id": item.id})
    except Exception as exc:
        db.session.rollback()
        logger.warning("Wishlist add failed: %s", exc)
        return jsonify({"ok": False, "error": "Server error"}), 500


@app.route("/wishlist/remove", methods=["POST"])
@login_required
def wishlist_remove():
    """Remove a product from the wishlist by URL."""
    from models import WishlistItem
    body = request.get_json(force=True, silent=True) or {}
    url = (body.get("product_url") or "").strip()
    item = WishlistItem.query.filter_by(
        user_id=current_user.id, product_url=url).first()
    if item:
        db.session.delete(item)
        db.session.commit()
    return jsonify({"ok": True})


# ── Price Alerts ────────────────────────────────────────────────────────

@app.route("/alerts")
@login_required
def alerts():
    """Show price alerts page."""
    from models import PriceAlert
    user_alerts = (PriceAlert.query
                   .filter_by(user_id=current_user.id)
                   .order_by(PriceAlert.created_at.desc())
                   .all())
    return render_template("alerts.html", alerts=user_alerts,
                           site_meta=SITE_META, is_logged_in=True)


@app.route("/alerts/add", methods=["POST"])
@login_required
def alerts_add():
    """Create a price-drop alert."""
    from models import PriceAlert
    body = request.get_json(force=True, silent=True) or {}
    url = (body.get("product_url") or "").strip()
    target = _coerce_float(body.get("target_price"))
    if not url or target is None:
        return jsonify({"ok": False, "error": "product_url and target_price required"}), 400
    # Avoid duplicates
    existing = PriceAlert.query.filter_by(
        user_id=current_user.id, product_url=url, is_active=True).first()
    if existing:
        existing.target_price = target
        db.session.commit()
        return jsonify({"ok": True, "id": existing.id})
    try:
        alert = PriceAlert(
            user_id=current_user.id,
            product_name=(body.get("product_name") or "")[:300],
            product_url=url[:500],
            website_source=(body.get("website_source") or "")[:100],
            current_price=_coerce_float(body.get("current_price")),
            target_price=target,
        )
        db.session.add(alert)
        db.session.commit()
        return jsonify({"ok": True, "id": alert.id})
    except Exception as exc:
        db.session.rollback()
        logger.warning("Alert add failed: %s", exc)
        return jsonify({"ok": False, "error": "Server error"}), 500


@app.route("/alerts/remove", methods=["POST"])
@login_required
def alerts_remove():
    """Deactivate a price alert."""
    from models import PriceAlert
    body = request.get_json(force=True, silent=True) or {}
    alert_id = body.get("id")
    if alert_id:
        alert = PriceAlert.query.filter_by(
            id=alert_id, user_id=current_user.id).first()
        if alert:
            db.session.delete(alert)
            db.session.commit()
    return jsonify({"ok": True})


# ── Trending ────────────────────────────────────────────────────────────

@app.route("/api/trending")
def api_trending():
    """Return top 8 most-clicked products from the last 7 days."""
    from models import OrderClick
    from sqlalchemy import func
    cutoff = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0)
    cutoff = cutoff.replace(day=max(1, cutoff.day - 7))
    top = (db.session.query(
               OrderClick.product_name,
               OrderClick.product_url,
               OrderClick.website_source,
               OrderClick.price,
               func.count(OrderClick.id).label("clicks"))
           .filter(OrderClick.timestamp >= cutoff)
           .group_by(OrderClick.product_url)
           .order_by(func.count(OrderClick.id).desc())
           .limit(8)
           .all())
    results = []
    for row in top:
        results.append({
            "product_name": row.product_name,
            "product_url": row.product_url,
            "website_source": row.website_source,
            "price": row.price,
            "clicks": row.clicks,
        })
    return jsonify({"trending": results})


# ── Outfit Builder ──────────────────────────────────────────────────────

@app.route("/outfit")
def outfit():
    """Outfit builder page — uses localStorage, no login required."""
    return render_template("outfit.html",
                           is_logged_in=current_user.is_authenticated)


# ── Dashboard ──────────────────────────────────────────────────────────

@app.route("/dashboard")
@login_required
def dashboard():
    """User dashboard with stats."""
    from models import (ScanHistory, WishlistItem, PriceAlert,
                        OrderClick, Notification)
    from sqlalchemy import func

    total_scans = ScanHistory.query.filter_by(user_id=current_user.id).count()
    wishlist_count = WishlistItem.query.filter_by(user_id=current_user.id).count()
    active_alerts = PriceAlert.query.filter_by(
        user_id=current_user.id, is_active=True).count()
    triggered_alerts = PriceAlert.query.filter_by(
        user_id=current_user.id, triggered=True).count()

    # Most scanned brands
    brand_stats = (db.session.query(
        ScanHistory.sites)
        .filter_by(user_id=current_user.id)
        .all())
    brand_counts = {}
    for row in brand_stats:
        try:
            for s in json.loads(row.sites):
                brand_counts[s] = brand_counts.get(s, 0) + 1
        except Exception:
            pass
    top_brands = sorted(brand_counts.items(), key=lambda x: -x[1])[:5]

    # Recent scans
    recent_scans = (ScanHistory.query
                    .filter_by(user_id=current_user.id)
                    .order_by(ScanHistory.timestamp.desc())
                    .limit(5).all())

    # Unread notification count
    unread = Notification.query.filter_by(
        user_id=current_user.id, is_read=False).count()

    return render_template("dashboard.html",
                           total_scans=total_scans,
                           wishlist_count=wishlist_count,
                           active_alerts=active_alerts,
                           triggered_alerts=triggered_alerts,
                           top_brands=top_brands,
                           recent_scans=recent_scans,
                           unread_count=unread,
                           site_meta=SITE_META,
                           is_logged_in=True)


# ── Price History ──────────────────────────────────────────────────────

@app.route("/api/price-history")
def api_price_history():
    """Return price history for a product URL."""
    from models import PriceHistory
    url = request.args.get("url", "").strip()
    if not url:
        return jsonify({"history": []})
    records = (PriceHistory.query
               .filter_by(product_url=url)
               .order_by(PriceHistory.recorded_at.asc())
               .limit(30)
               .all())
    return jsonify({"history": [
        {"price": r.price,
         "date": r.recorded_at.strftime("%d %b")}
        for r in records
    ]})


@app.route("/api/price-history/record", methods=["POST"])
def record_price():
    """Record a price data point (called during scan results)."""
    from models import PriceHistory
    body = request.get_json(force=True, silent=True) or {}
    url = (body.get("product_url") or "").strip()
    price = _coerce_float(body.get("price"))
    if not url or price is None:
        return jsonify({"ok": False}), 400
    try:
        record = PriceHistory(
            product_url=url[:500],
            product_name=(body.get("product_name") or "")[:300],
            website_source=(body.get("website_source") or "")[:100],
            price=price,
        )
        db.session.add(record)
        db.session.commit()
        return jsonify({"ok": True})
    except Exception:
        db.session.rollback()
        return jsonify({"ok": False}), 500


# ── Currency Conversion ────────────────────────────────────────────────

# Simple static rates (PKR base) — in production use a live API
CURRENCY_RATES = {
    "PKR": 1,
    "USD": 0.0036,
    "GBP": 0.0028,
    "EUR": 0.0033,
    "AED": 0.013,
    "SAR": 0.013,
}

@app.route("/api/currencies")
def api_currencies():
    """Return supported currencies and rates."""
    return jsonify({"base": "PKR", "rates": CURRENCY_RATES})


# ── Smart Recommendations ─────────────────────────────────────────────

@app.route("/api/recommendations")
def api_recommendations():
    """Return product recommendations based on current scan context."""
    from models import OrderClick
    from sqlalchemy import func

    colour = request.args.get("colour", "").strip()
    brand = request.args.get("brand", "").strip()
    min_p = _coerce_float(request.args.get("min_price"))
    max_p = _coerce_float(request.args.get("max_price"))

    query = OrderClick.query
    if brand:
        query = query.filter(OrderClick.website_source == brand)
    if min_p:
        query = query.filter(OrderClick.price >= min_p * 0.7)
    if max_p:
        query = query.filter(OrderClick.price <= max_p * 1.3)

    recs = (query
            .order_by(func.count(OrderClick.id).desc())
            .group_by(OrderClick.product_url)
            .limit(6)
            .all())

    return jsonify({"recommendations": [
        {"product_name": r.product_name,
         "product_url": r.product_url,
         "price": r.price,
         "website_source": r.website_source}
        for r in recs
    ]})


# ── Export Results ─────────────────────────────────────────────────────

@app.route("/api/export-csv", methods=["POST"])
def export_csv():
    """Generate a CSV from scan results."""
    import csv
    import io
    body = request.get_json(force=True, silent=True) or {}
    products = body.get("products", [])
    if not products:
        return jsonify({"error": "No products to export"}), 400

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Product Name", "Price (PKR)", "Brand", "URL", "Colour", "Fabric"])
    for p in products:
        writer.writerow([
            p.get("product_name", ""),
            p.get("price", ""),
            p.get("website_source_name", p.get("website_source", "")),
            p.get("product_url", ""),
            p.get("colour", ""),
            p.get("fabric", ""),
        ])

    csv_content = output.getvalue()
    return app.response_class(
        csv_content,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=webscaner-results.csv"}
    )


# ── Scheduled Scans ───────────────────────────────────────────────────

@app.route("/api/scheduled-scans")
@login_required
def api_scheduled_scans():
    """List user's scheduled scans."""
    from models import ScheduledScan
    scans = (ScheduledScan.query
             .filter_by(user_id=current_user.id)
             .order_by(ScheduledScan.created_at.desc())
             .all())
    return jsonify({"scans": [{
        "id": s.id,
        "label": s.label,
        "sites": json.loads(s.sites),
        "colour": s.colour,
        "fabric": s.fabric,
        "gender": s.gender,
        "frequency": s.frequency,
        "is_active": s.is_active,
        "last_run": s.last_run.isoformat() if s.last_run else None,
    } for s in scans]})


@app.route("/api/scheduled-scans/add", methods=["POST"])
@login_required
def add_scheduled_scan():
    """Create a scheduled scan."""
    from models import ScheduledScan
    body = request.get_json(force=True, silent=True) or {}
    sites = body.get("sites", [])
    if not sites:
        return jsonify({"ok": False, "error": "No sites selected"}), 400
    try:
        scan = ScheduledScan(
            user_id=current_user.id,
            label=(body.get("label") or "")[:200],
            sites=json.dumps(sites),
            colour=body.get("colour") or None,
            fabric=body.get("fabric") or None,
            gender=body.get("gender") or None,
            min_price=_coerce_float(body.get("min_price")),
            max_price=_coerce_float(body.get("max_price")),
            shoe_size=body.get("shoe_size") or None,
            shoe_type=body.get("shoe_type") or None,
            toy_search=body.get("toy_search") or None,
            frequency=body.get("frequency", "weekly"),
        )
        db.session.add(scan)
        db.session.commit()
        return jsonify({"ok": True, "id": scan.id})
    except Exception as exc:
        db.session.rollback()
        logger.warning("Scheduled scan add failed: %s", exc)
        return jsonify({"ok": False, "error": "Server error"}), 500


@app.route("/api/scheduled-scans/remove", methods=["POST"])
@login_required
def remove_scheduled_scan():
    """Delete a scheduled scan."""
    from models import ScheduledScan
    body = request.get_json(force=True, silent=True) or {}
    scan_id = body.get("id")
    if scan_id:
        scan = ScheduledScan.query.filter_by(
            id=scan_id, user_id=current_user.id).first()
        if scan:
            db.session.delete(scan)
            db.session.commit()
    return jsonify({"ok": True})


# ── Notifications ──────────────────────────────────────────────────────

@app.route("/api/notifications")
@login_required
def api_notifications():
    """Return recent notifications."""
    from models import Notification
    notifs = (Notification.query
              .filter_by(user_id=current_user.id)
              .order_by(Notification.created_at.desc())
              .limit(20)
              .all())
    return jsonify({"notifications": [{
        "id": n.id,
        "type": n.type,
        "title": n.title,
        "body": n.body,
        "link": n.link,
        "is_read": n.is_read,
        "created_at": n.created_at.strftime("%d %b %Y, %H:%M"),
    } for n in notifs],
        "unread_count": sum(1 for n in notifs if not n.is_read)
    })


@app.route("/api/notifications/read", methods=["POST"])
@login_required
def mark_notifications_read():
    """Mark notifications as read."""
    from models import Notification
    body = request.get_json(force=True, silent=True) or {}
    ids = body.get("ids", [])
    if ids:
        Notification.query.filter(
            Notification.id.in_(ids),
            Notification.user_id == current_user.id
        ).update({"is_read": True}, synchronize_session=False)
    else:
        # Mark all as read
        Notification.query.filter_by(
            user_id=current_user.id, is_read=False
        ).update({"is_read": True}, synchronize_session=False)
    db.session.commit()
    return jsonify({"ok": True})


# ── Recently Viewed ────────────────────────────────────────────────────

@app.route("/api/recently-viewed")
def api_recently_viewed():
    """Return recently viewed products (from localStorage sync or DB)."""
    from models import ProductView
    if current_user.is_authenticated:
        views = (ProductView.query
                 .filter_by(user_id=current_user.id)
                 .order_by(ProductView.viewed_at.desc())
                 .limit(12)
                 .all())
    else:
        session_id = request.args.get("session_id", "")
        if not session_id:
            return jsonify({"items": []})
        views = (ProductView.query
                 .filter_by(session_id=session_id)
                 .order_by(ProductView.viewed_at.desc())
                 .limit(12)
                 .all())

    seen_urls = set()
    items = []
    for v in views:
        if v.product_url not in seen_urls:
            seen_urls.add(v.product_url)
            items.append({
                "product_name": v.product_name,
                "product_url": v.product_url,
                "image_url": v.image_url,
                "price": v.price,
                "website_source": v.website_source,
            })
    return jsonify({"items": items})


@app.route("/api/recently-viewed/add", methods=["POST"])
def add_recently_viewed():
    """Record a product view."""
    from models import ProductView
    body = request.get_json(force=True, silent=True) or {}
    url = (body.get("product_url") or "").strip()
    if not url:
        return jsonify({"ok": False}), 400
    try:
        view = ProductView(
            user_id=current_user.id if current_user.is_authenticated else None,
            session_id=body.get("session_id") or None,
            product_name=(body.get("product_name") or "")[:300],
            product_url=url[:500],
            image_url=(body.get("image_url") or "")[:500],
            price=_coerce_float(body.get("price")),
            website_source=(body.get("website_source") or "")[:100],
        )
        db.session.add(view)
        db.session.commit()
        return jsonify({"ok": True})
    except Exception:
        db.session.rollback()
        return jsonify({"ok": False}), 500


# ── Bulk Wishlist ──────────────────────────────────────────────────────

@app.route("/wishlist/bulk-add", methods=["POST"])
@login_required
def wishlist_bulk_add():
    """Add multiple products to wishlist at once."""
    from models import WishlistItem
    body = request.get_json(force=True, silent=True) or {}
    products = body.get("products", [])
    added = 0
    for p in products[:50]:  # cap at 50
        url = (p.get("product_url") or "").strip()
        if not url:
            continue
        existing = WishlistItem.query.filter_by(
            user_id=current_user.id, product_url=url).first()
        if existing:
            continue
        item = WishlistItem(
            user_id=current_user.id,
            product_name=(p.get("product_name") or "")[:300],
            price=_coerce_float(p.get("price")),
            image_url=(p.get("image_url") or "")[:500],
            product_url=url[:500],
            website_source=(p.get("website_source") or "")[:100],
        )
        db.session.add(item)
        added += 1
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
    return jsonify({"ok": True, "added": added})


@app.route("/wishlist/bulk-remove", methods=["POST"])
@login_required
def wishlist_bulk_remove():
    """Remove multiple products from wishlist."""
    from models import WishlistItem
    body = request.get_json(force=True, silent=True) or {}
    urls = body.get("urls", [])
    if urls:
        WishlistItem.query.filter(
            WishlistItem.user_id == current_user.id,
            WishlistItem.product_url.in_(urls)
        ).delete(synchronize_session=False)
        db.session.commit()
    return jsonify({"ok": True})


# ── Outfit Sharing ─────────────────────────────────────────────────────

@app.route("/outfit/share", methods=["POST"])
def outfit_share():
    """Generate a shareable outfit link (stores in session/returns ID)."""
    import hashlib
    body = request.get_json(force=True, silent=True) or {}
    outfit_data = body.get("outfit", {})
    if not outfit_data:
        return jsonify({"ok": False, "error": "Empty outfit"}), 400
    # Create a hash-based ID for the outfit
    data_str = json.dumps(outfit_data, sort_keys=True)
    outfit_id = hashlib.md5(data_str.encode()).hexdigest()[:10]
    # Store in a simple file-based approach (in-memory for now)
    if not hasattr(app, '_shared_outfits'):
        app._shared_outfits = {}
    app._shared_outfits[outfit_id] = outfit_data
    return jsonify({"ok": True, "id": outfit_id,
                    "url": f"/outfit/shared/{outfit_id}"})


@app.route("/outfit/shared/<outfit_id>")
def outfit_shared(outfit_id):
    """View a shared outfit."""
    outfits = getattr(app, '_shared_outfits', {})
    outfit_data = outfits.get(outfit_id, {})
    return render_template("outfit_shared.html",
                           outfit=outfit_data,
                           outfit_id=outfit_id,
                           is_logged_in=current_user.is_authenticated)


# ── Size Guide ─────────────────────────────────────────────────────────

SIZE_GUIDES = {
    "fashion": {
        "title": "Fashion Size Guide",
        "headers": ["Size", "Chest (in)", "Waist (in)", "Hip (in)"],
        "rows": [
            ["XS", "32-34", "26-28", "34-36"],
            ["S",  "34-36", "28-30", "36-38"],
            ["M",  "38-40", "32-34", "40-42"],
            ["L",  "42-44", "36-38", "44-46"],
            ["XL", "46-48", "40-42", "48-50"],
        ]
    },
    "footwear": {
        "title": "Footwear Size Guide",
        "headers": ["EU", "UK", "US (Men)", "US (Women)", "CM"],
        "rows": [
            ["36", "3", "4", "5.5", "22.5"],
            ["37", "4", "5", "6.5", "23.5"],
            ["38", "5", "6", "7.5", "24"],
            ["39", "6", "7", "8.5", "25"],
            ["40", "7", "8", "9.5", "25.5"],
            ["41", "7.5", "8.5", "10", "26"],
            ["42", "8", "9", "10.5", "27"],
            ["43", "9", "10", "11.5", "27.5"],
            ["44", "10", "11", "12.5", "28.5"],
            ["45", "11", "12", "13.5", "29"],
        ]
    },
}

@app.route("/api/size-guide")
def api_size_guide():
    """Return size guide for a category."""
    category = request.args.get("category", "fashion")
    guide = SIZE_GUIDES.get(category, SIZE_GUIDES["fashion"])
    return jsonify(guide)


# ── Compare Page ──────────────────────────────────────────────────────

@app.route("/compare")
def compare_page():
    """Side-by-side product comparison view."""
    return render_template("compare.html",
                           is_logged_in=current_user.is_authenticated)


# ── QR Code ──────────────────────────────────────────────────────────────────

@app.route("/qrcode.png")
def qr_code():
    """Generate a QR code pointing to this server's LAN address."""
    import io
    import socket
    import qrcode

    # Detect local network IP
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
    except Exception:
        local_ip = "127.0.0.1"

    url = f"http://{local_ip}:5000/"
    img = qrcode.make(url, box_size=6, border=2)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return app.response_class(buf.read(), mimetype="image/png")


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    os.makedirs(app.instance_path, exist_ok=True)
    from models import (ScanTarget, SearchFilter, ScanResult, OrderClick,  # noqa: F401
                        ScanHistory, WishlistItem, PriceAlert,
                        PriceHistory, ScheduledScan, Notification, ProductView)
    with app.app_context():
        db.create_all()
    app.run(host="0.0.0.0", debug=True)
