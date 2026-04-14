from datetime import datetime, timezone
from flask_login import UserMixin
from extensions import db


class User(db.Model, UserMixin):
    """Registered users of the WebScaner app."""
    __tablename__ = "users"

    id            = db.Column(db.Integer, primary_key=True)
    name          = db.Column(db.String(100), nullable=False)
    email         = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at    = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    last_login    = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        return {
            "id":         self.id,
            "name":       self.name,
            "email":      self.email,
            "created_at": self.created_at.isoformat(),
            "last_login": self.last_login.isoformat() if self.last_login else None,
        }


class ScanTarget(db.Model):
    __tablename__ = "scan_targets"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    base_url = db.Column(db.String(500), nullable=False, unique=True)
    logo = db.Column(db.String(500), nullable=True)

    results = db.relationship("ScanResult", backref="target", lazy=True)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "base_url": self.base_url,
            "logo": self.logo,
        }


class SearchFilter(db.Model):
    __tablename__ = "search_filters"

    id = db.Column(db.Integer, primary_key=True)
    colour = db.Column(db.String(50), nullable=True)
    fabric_type = db.Column(db.String(100), nullable=True)
    price_min = db.Column(db.Float, nullable=True)
    price_max = db.Column(db.Float, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "colour": self.colour,
            "fabric_type": self.fabric_type,
            "price_min": self.price_min,
            "price_max": self.price_max,
        }


class ScanResult(db.Model):
    __tablename__ = "scan_results"

    id = db.Column(db.Integer, primary_key=True)
    product_name = db.Column(db.String(300), nullable=False)
    price = db.Column(db.Float, nullable=True)
    image_url = db.Column(db.String(500), nullable=True)
    product_url = db.Column(db.String(500), nullable=False)
    website_source = db.Column(db.Integer, db.ForeignKey("scan_targets.id"), nullable=False)
    timestamp = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "product_name": self.product_name,
            "price": self.price,
            "image_url": self.image_url,
            "product_url": self.product_url,
            "website_source": self.website_source,
            "timestamp": self.timestamp.isoformat(),
        }


class ScanHistory(db.Model):
    """Records each scan a logged-in user performs."""
    __tablename__ = "scan_history"

    id           = db.Column(db.Integer, primary_key=True)
    user_id      = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    sites        = db.Column(db.Text, nullable=False)          # JSON array of site keys
    colour       = db.Column(db.String(50), nullable=True)
    fabric       = db.Column(db.String(100), nullable=True)
    gender       = db.Column(db.String(20), nullable=True)
    min_price    = db.Column(db.Float, nullable=True)
    max_price    = db.Column(db.Float, nullable=True)
    shoe_size    = db.Column(db.String(20), nullable=True)
    shoe_type    = db.Column(db.String(50), nullable=True)
    toy_search   = db.Column(db.String(200), nullable=True)
    result_count = db.Column(db.Integer, default=0)
    timestamp    = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    user = db.relationship("User", backref="scan_history")


class WishlistItem(db.Model):
    """Products saved by a user."""
    __tablename__ = "wishlist_items"

    id             = db.Column(db.Integer, primary_key=True)
    user_id        = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    product_name   = db.Column(db.String(300), nullable=False)
    price          = db.Column(db.Float, nullable=True)
    image_url      = db.Column(db.String(500), nullable=True)
    product_url    = db.Column(db.String(500), nullable=False)
    website_source = db.Column(db.String(100), nullable=False)
    added_at       = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    user = db.relationship("User", backref="wishlist_items")


class PriceAlert(db.Model):
    """Price-drop alerts set by users."""
    __tablename__ = "price_alerts"

    id             = db.Column(db.Integer, primary_key=True)
    user_id        = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    product_name   = db.Column(db.String(300), nullable=False)
    product_url    = db.Column(db.String(500), nullable=False)
    website_source = db.Column(db.String(100), nullable=False)
    current_price  = db.Column(db.Float, nullable=True)
    target_price   = db.Column(db.Float, nullable=False)
    is_active      = db.Column(db.Boolean, default=True)
    triggered      = db.Column(db.Boolean, default=False)
    created_at     = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    user = db.relationship("User", backref="price_alerts")


class PriceHistory(db.Model):
    """Tracks price changes over time for wishlisted/alerted products."""
    __tablename__ = "price_history"

    id             = db.Column(db.Integer, primary_key=True)
    product_url    = db.Column(db.String(500), nullable=False, index=True)
    product_name   = db.Column(db.String(300), nullable=False)
    website_source = db.Column(db.String(100), nullable=False)
    price          = db.Column(db.Float, nullable=False)
    recorded_at    = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class ScheduledScan(db.Model):
    """User-configured recurring scans."""
    __tablename__ = "scheduled_scans"

    id           = db.Column(db.Integer, primary_key=True)
    user_id      = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    label        = db.Column(db.String(200), nullable=True)
    sites        = db.Column(db.Text, nullable=False)          # JSON array
    colour       = db.Column(db.String(50), nullable=True)
    fabric       = db.Column(db.String(100), nullable=True)
    gender       = db.Column(db.String(20), nullable=True)
    min_price    = db.Column(db.Float, nullable=True)
    max_price    = db.Column(db.Float, nullable=True)
    shoe_size    = db.Column(db.String(20), nullable=True)
    shoe_type    = db.Column(db.String(50), nullable=True)
    toy_search   = db.Column(db.String(200), nullable=True)
    frequency    = db.Column(db.String(20), default="weekly")  # daily | weekly
    is_active    = db.Column(db.Boolean, default=True)
    last_run     = db.Column(db.DateTime, nullable=True)
    created_at   = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    user = db.relationship("User", backref="scheduled_scans")


class Notification(db.Model):
    """In-app notifications for users."""
    __tablename__ = "notifications"

    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    type       = db.Column(db.String(50), nullable=False)      # price_drop | scan_complete | welcome
    title      = db.Column(db.String(200), nullable=False)
    body       = db.Column(db.Text, nullable=True)
    link       = db.Column(db.String(500), nullable=True)
    is_read    = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    user = db.relationship("User", backref="notifications")


class ProductView(db.Model):
    """Tracks recently viewed products per user (via localStorage sync)."""
    __tablename__ = "product_views"

    id             = db.Column(db.Integer, primary_key=True)
    user_id        = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    session_id     = db.Column(db.String(100), nullable=True)  # for guests
    product_name   = db.Column(db.String(300), nullable=False)
    product_url    = db.Column(db.String(500), nullable=False)
    image_url      = db.Column(db.String(500), nullable=True)
    price          = db.Column(db.Float, nullable=True)
    website_source = db.Column(db.String(100), nullable=False)
    viewed_at      = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class OrderClick(db.Model):
    """Records every time a user clicks "Order Now" on a product card."""

    __tablename__ = "order_clicks"

    id             = db.Column(db.Integer, primary_key=True)
    product_name   = db.Column(db.String(300), nullable=False)
    product_url    = db.Column(db.String(500), nullable=False)
    website_source = db.Column(db.String(100), nullable=False)   # site key, e.g. "khaadi"
    price          = db.Column(db.Float, nullable=True)
    timestamp      = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    def to_dict(self):
        return {
            "id":             self.id,
            "product_name":   self.product_name,
            "product_url":    self.product_url,
            "website_source": self.website_source,
            "price":          self.price,
            "timestamp":      self.timestamp.isoformat(),
        }
