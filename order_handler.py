"""
order_handler.py
Flask Blueprint that handles order-click events.

Routes
──────
POST /order/log
    Receives a JSON body describing the product the user clicked "Order Now"
    on, writes an OrderClick row to the database, and returns
    {"ok": true, "id": <row_id>}.

    The actual navigation to the retailer's site is performed client-side via
    window.open() — this endpoint is purely for logging.

Request body
────────────
{
  "product_name":   str   (required)
  "product_url":    str   (required)
  "website_source": str   (required)  — site key, e.g. "khaadi"
  "price":          float (optional)
}

Response
────────
{"ok": true,  "id": <int>}          on success
{"ok": true,  "id": null}           on DB error (logged server-side; user not blocked)
{"ok": false, "error": "...", "code": "..."} on bad input
"""

import logging
from datetime import datetime, timezone

from flask import Blueprint, request, jsonify

order_bp = Blueprint("order", __name__)
logger   = logging.getLogger(__name__)


@order_bp.route("/order/log", methods=["POST"])
def log_order_click():
    """Log an order-click event and return {"ok": true}."""
    from extensions import db
    from models import OrderClick

    body = request.get_json(force=True, silent=True) or {}

    product_name   = (body.get("product_name")   or "")[:300].strip()
    product_url    = (body.get("product_url")    or "")[:500].strip()
    website_source = (body.get("website_source") or "")[:100].strip()
    price_raw      = body.get("price")

    if not product_url:
        return jsonify({
            "ok":    False,
            "error": "product_url is required.",
            "code":  "MISSING_URL",
        }), 400

    try:
        price = float(price_raw) if price_raw not in (None, "") else None
    except (TypeError, ValueError):
        price = None

    try:
        click = OrderClick(
            product_name   = product_name,
            product_url    = product_url,
            website_source = website_source,
            price          = price,
            timestamp      = datetime.now(timezone.utc),
        )
        db.session.add(click)
        db.session.commit()
        logger.info(
            "Order click logged [id=%d]: %s → %.60s",
            click.id, website_source, product_name,
        )
        return jsonify({"ok": True, "id": click.id})

    except Exception as exc:
        db.session.rollback()
        logger.warning("Failed to log order click: %s", exc)
        # Logging failure must never block the user from completing their order.
        return jsonify({"ok": True, "id": None})
