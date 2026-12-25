
import os
import hmac
import secrets
import sqlite3

from pathlib import Path
from contextlib import contextmanager
from datetime import datetime, timedelta
from functools import wraps

from flask import (
    Flask,
    render_template,
    jsonify,
    request,
    session,
    redirect,
    url_for
)
from werkzeug.middleware.proxy_fix import ProxyFix

try:
    from authlib.integrations.flask_client import OAuth
except ImportError:
    OAuth = None


# =========================================================
# APPLICATION CONFIGURATION
# =========================================================

app = Flask(__name__)
app.wsgi_app = ProxyFix(
    app.wsgi_app,
    x_for=1,
    x_proto=1,
    x_host=1,
    x_port=1
)

DATABASE = Path(__file__).parent / "parking.db"
TOTAL_SLOTS = 10

SECRET_KEY = os.environ.get("PARKING_SECRET_KEY")
STAFF_PASSWORD = os.environ.get("PARKING_STAFF_PASSWORD")

if not SECRET_KEY or not STAFF_PASSWORD:
    raise RuntimeError(
        "Missing environment variables. Configure "
        "PARKING_SECRET_KEY and PARKING_STAFF_PASSWORD."
    )

app.secret_key = SECRET_KEY

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("PARKING_HTTPS") == "1"
)

GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "").strip()
GOOGLE_REDIRECT_URI = os.environ.get("GOOGLE_REDIRECT_URI", "").strip()

oauth = OAuth(app) if OAuth is not None else None
google_oauth = None

if oauth is not None and GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET:
    google_oauth = oauth.register(
        name="google",
        client_id=GOOGLE_CLIENT_ID,
        client_secret=GOOGLE_CLIENT_SECRET,
        server_metadata_url=(
            "https://accounts.google.com/.well-known/openid-configuration"
        ),
        client_kwargs={"scope": "openid email profile"}
    )


def is_google_oauth_configured():
    return google_oauth is not None


def get_csrf_token():
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


def validate_csrf_token():
    expected = session.get("csrf_token", "")
    submitted = request.form.get("csrf_token", "")
    return bool(
        expected
        and submitted
        and hmac.compare_digest(expected, submitted)
    )


app.jinja_env.globals["csrf_token"] = get_csrf_token


# =========================================================
# DATABASE CONNECTION
# =========================================================

@contextmanager
def get_connection():
    connection = sqlite3.connect(DATABASE, timeout=10)
    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        with connection:
            yield connection
    finally:
        connection.close()


def get_current_time():
    return datetime.now().isoformat(timespec="seconds")


# =========================================================
# AUTHENTICATION & ACCESS CONTROL
# =========================================================

def auth_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        if not (session.get("is_customer") or session.get("is_staff")):

            if request.path.startswith("/api/"):
                return jsonify({
                    "error": "Authentication required"
                }), 401

            return redirect(url_for("home"))

        return function(*args, **kwargs)

    return wrapper


def customer_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        if session.get("is_staff"):
            if request.path.startswith("/api/"):
                return jsonify({
                    "error": "Customer login required"
                }), 403

            return redirect(url_for("staff_dashboard"))

        if not session.get("is_customer"):

            if request.path.startswith("/api/"):
                return jsonify({
                    "error": "Customer login required"
                }), 401

            return redirect(url_for("customer_login"))

        return function(*args, **kwargs)

    return wrapper


def staff_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        if not session.get("is_staff"):

            if request.path.startswith("/api/"):
                return jsonify({
                    "error": "Staff login required"
                }), 401

            return redirect(url_for("staff_login"))

        return function(*args, **kwargs)

    return wrapper


# =========================================================
# DATABASE INITIALIZATION
# =========================================================

def initialize_database():

    with get_connection() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS parking_slots (
                slot_id INTEGER PRIMARY KEY,
                status TEXT NOT NULL DEFAULT 'available',
                updated_at TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS parking_events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                slot_id INTEGER NOT NULL,
                event_type TEXT NOT NULL,
                event_time TEXT NOT NULL,
                FOREIGN KEY (slot_id)
                    REFERENCES parking_slots(slot_id)
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS parking_sessions (
                session_id INTEGER PRIMARY KEY AUTOINCREMENT,
                slot_id INTEGER NOT NULL,
                entry_time TEXT NOT NULL,
                exit_time TEXT,
                duration_minutes REAL,
                FOREIGN KEY (slot_id)
                    REFERENCES parking_slots(slot_id)
            )
        """)

        for slot_id in range(1, TOTAL_SLOTS + 1):

            connection.execute("""
                INSERT OR IGNORE INTO parking_slots
                    (slot_id, status, updated_at)
                VALUES (?, 'available', ?)
            """, (slot_id, get_current_time()))


initialize_database()


# =========================================================
# ROLE SELECTION & CUSTOMER PORTAL
# =========================================================

@app.route("/")
def home():
    return render_template("role_select.html")


@app.route("/customer/login", methods=["GET"])
def customer_login():
    if session.get("is_customer"):
        return redirect(url_for("customer"))

    if session.get("is_staff"):
        return redirect(url_for("staff_dashboard"))

    error = session.pop("auth_error", None)

    return render_template(
        "customer_login.html",
        google_configured=is_google_oauth_configured(),
        oauth_library_installed=(OAuth is not None),
        error=error
    )


@app.route("/customer/login/google", methods=["GET"])
def customer_google_login():
    if session.get("is_customer"):
        return redirect(url_for("customer"))

    if session.get("is_staff"):
        return redirect(url_for("staff_dashboard"))

    if not is_google_oauth_configured():
        return render_template(
            "customer_login.html",
            google_configured=False,
            oauth_library_installed=(OAuth is not None),
            error=(
                "Google OAuth is not configured yet. Set "
                "GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET during deployment."
            )
        ), 503

    redirect_uri = (
        GOOGLE_REDIRECT_URI
        or url_for("customer_google_callback", _external=True)
    )

    return google_oauth.authorize_redirect(redirect_uri)


@app.route("/customer/auth/callback", methods=["GET"])
def customer_google_callback():
    if not is_google_oauth_configured():
        return render_template(
            "customer_login.html",
            google_configured=False,
            oauth_library_installed=(OAuth is not None),
            error=(
                "Google OAuth is not configured on this server."
            )
        ), 503

    if request.args.get("error"):
        session["auth_error"] = "Google sign-in was cancelled or denied."
        return redirect(url_for("customer_login"))

    try:
        token = google_oauth.authorize_access_token()
        userinfo = token.get("userinfo")
        if not userinfo:
            userinfo = google_oauth.userinfo()
    except Exception:
        session["auth_error"] = (
            "Google authentication could not be verified. Please try again."
        )
        return redirect(url_for("customer_login"))

    if not userinfo or not userinfo.get("sub") or not userinfo.get("email"):
        session["auth_error"] = (
            "Google account did not provide required profile details."
        )
        return redirect(url_for("customer_login"))

    if userinfo.get("email_verified") is False:
        session["auth_error"] = (
            "Please verify your Google email address before signing in."
        )
        return redirect(url_for("customer_login"))

    session.clear()
    session["is_customer"] = True
    session["customer_sub"] = userinfo["sub"]
    session["customer_email"] = userinfo["email"]
    session["customer_name"] = userinfo.get("name") or userinfo["email"]

    return redirect(url_for("customer"))


@app.route("/customer")
@customer_required
def customer():
    return render_template(
        "index.html",
        is_staff=False,
        customer_name=session.get("customer_name"),
        customer_email=session.get("customer_email")
    )


@app.route("/customer/logout", methods=["POST"])
@customer_required
def customer_logout():
    if not validate_csrf_token():
        return jsonify({"error": "Invalid CSRF token"}), 403

    session.clear()
    return redirect(url_for("home"))


# =========================================================
# STAFF PORTAL
# =========================================================

@app.route("/staff")
def staff_home():
    return redirect(url_for("staff_login"))


@app.route("/staff/login", methods=["GET", "POST"])
def staff_login():

    if session.get("is_staff"):
        return redirect(url_for("staff_dashboard"))

    if request.method == "POST":

        password = request.form.get("password", "")

        if hmac.compare_digest(password, STAFF_PASSWORD):

            session.clear()
            session["is_staff"] = True

            return redirect(url_for("staff_dashboard"))

        return render_template(
            "staff_login.html",
            error="Incorrect password. Please try again."
        ), 401

    return render_template("staff_login.html", error=None)


@app.route("/staff/dashboard")
@staff_required
def staff_dashboard():
    return render_template("index.html", is_staff=True)


@app.route("/staff/logout", methods=["POST"])
@staff_required
def staff_logout():
    if not validate_csrf_token():
        return jsonify({"error": "Invalid CSRF token"}), 403

    session.clear()
    return redirect(url_for("home"))


# =========================================================
# STAFF PARKING HISTORY PAGE
# =========================================================

@app.route("/history")
@staff_required
def history():
    return render_template("history.html")


# =========================================================
# PARKING SLOTS API
# =========================================================

@app.route("/api/slots", methods=["GET"])
@auth_required
def get_slots():

    with get_connection() as connection:

        slots = connection.execute("""
            SELECT slot_id, status
            FROM parking_slots
            ORDER BY slot_id
        """).fetchall()

    response = jsonify([dict(slot) for slot in slots])
    response.headers["Cache-Control"] = "no-store"

    return response


# =========================================================
# UPDATE PARKING SLOT - STAFF ONLY
# =========================================================

@app.route("/api/slots/<int:slot_id>", methods=["POST"])
@staff_required
def update_slot(slot_id):

    data = request.get_json(silent=True) or {}
    new_status = data.get("status")

    if new_status not in ("available", "occupied"):
        return jsonify({
            "error": "Invalid parking status"
        }), 400

    if not 1 <= slot_id <= TOTAL_SLOTS:
        return jsonify({
            "error": "Invalid parking slot"
        }), 404

    now = get_current_time()

    with get_connection() as connection:

        current = connection.execute("""
            SELECT status
            FROM parking_slots
            WHERE slot_id = ?
        """, (slot_id,)).fetchone()

        if current is None:
            return jsonify({
                "error": "Parking slot not found"
            }), 404

        old_status = current["status"]

        if old_status != new_status:

            connection.execute("""
                UPDATE parking_slots
                SET status = ?, updated_at = ?
                WHERE slot_id = ?
            """, (new_status, now, slot_id))

            event_type = (
                "ENTRY" if new_status == "occupied" else "EXIT"
            )

            connection.execute("""
                INSERT INTO parking_events
                    (slot_id, event_type, event_time)
                VALUES (?, ?, ?)
            """, (slot_id, event_type, now))

            if new_status == "occupied":

                connection.execute("""
                    INSERT INTO parking_sessions
                        (slot_id, entry_time, exit_time, duration_minutes)
                    VALUES (?, ?, NULL, NULL)
                """, (slot_id, now))

            else:

                parking_session = connection.execute("""
                    SELECT session_id, entry_time
                    FROM parking_sessions
                    WHERE slot_id = ?
                      AND exit_time IS NULL
                    ORDER BY session_id DESC
                    LIMIT 1
                """, (slot_id,)).fetchone()

                if parking_session is not None:

                    entry_time = datetime.fromisoformat(
                        parking_session["entry_time"]
                    )

                    exit_time = datetime.fromisoformat(now)

                    duration = max(
                        0.0,
                        (exit_time - entry_time).total_seconds() / 60
                    )

                    connection.execute("""
                        UPDATE parking_sessions
                        SET exit_time = ?,
                            duration_minutes = ?
                        WHERE session_id = ?
                    """, (
                        now,
                        round(duration, 2),
                        parking_session["session_id"]
                    ))

    return jsonify({
        "slot_id": slot_id,
        "status": new_status,
        "updated_at": now
    })


# =========================================================
# STAFF PARKING EVENTS API
# =========================================================

@app.route("/api/events", methods=["GET"])
@staff_required
def get_events():

    with get_connection() as connection:

        events = connection.execute("""
            SELECT event_id, slot_id, event_type, event_time
            FROM parking_events
            ORDER BY event_id DESC
            LIMIT 100
        """).fetchall()

    return jsonify([dict(event) for event in events])


# =========================================================
# STAFF PARKING SESSIONS API
# =========================================================

@app.route("/api/sessions", methods=["GET"])
@staff_required
def get_sessions():

    with get_connection() as connection:

        sessions = connection.execute("""
            SELECT
                session_id,
                slot_id,
                entry_time,
                exit_time,
                duration_minutes,
                CASE
                    WHEN exit_time IS NULL
                    THEN 'ACTIVE'
                    ELSE 'COMPLETED'
                END AS session_status
            FROM parking_sessions
            ORDER BY session_id DESC
        """).fetchall()

    return jsonify([dict(item) for item in sessions])


# =========================================================
# STAFF SESSION ANALYTICS
# =========================================================

@app.route("/api/analytics", methods=["GET"])
@staff_required
def get_analytics():

    with get_connection() as connection:

        summary = connection.execute("""
            SELECT
                COUNT(*) AS total_sessions,

                SUM(CASE WHEN exit_time IS NOT NULL
                    THEN 1 ELSE 0 END) AS completed_sessions,

                SUM(CASE WHEN exit_time IS NULL
                    THEN 1 ELSE 0 END) AS active_sessions,

                AVG(CASE WHEN exit_time IS NOT NULL
                    THEN duration_minutes END) AS average_duration_minutes,

                MAX(CASE WHEN exit_time IS NOT NULL
                    THEN duration_minutes END) AS longest_duration_minutes

            FROM parking_sessions
        """).fetchone()

    return jsonify({
        "total_sessions": summary["total_sessions"] or 0,
        "completed_sessions": summary["completed_sessions"] or 0,
        "active_sessions": summary["active_sessions"] or 0,

        "average_duration_minutes": round(
            summary["average_duration_minutes"] or 0, 2
        ),

        "longest_duration_minutes": round(
            summary["longest_duration_minutes"] or 0, 2
        )
    })


# =========================================================
# DAILY PARKING ACTIVITY
# =========================================================

@app.route("/api/analytics/daily", methods=["GET"])
@staff_required
def get_daily_activity():

    with get_connection() as connection:

        rows = connection.execute("""
            SELECT
                date(event_time) AS activity_date,

                SUM(CASE WHEN event_type = 'ENTRY'
                    THEN 1 ELSE 0 END) AS entries,

                SUM(CASE WHEN event_type = 'EXIT'
                    THEN 1 ELSE 0 END) AS exits

            FROM parking_events

            WHERE date(event_time)
                >= date('now', 'localtime', '-6 days')

              AND date(event_time)
                <= date('now', 'localtime')

            GROUP BY date(event_time)
            ORDER BY activity_date
        """).fetchall()

    today = datetime.now().date()

    daily_data = {
        (today - timedelta(days=offset)).isoformat(): {
            "entries": 0,
            "exits": 0
        }
        for offset in range(6, -1, -1)
    }

    for row in rows:

        activity_date = row["activity_date"]

        if activity_date in daily_data:

            daily_data[activity_date] = {
                "entries": row["entries"] or 0,
                "exits": row["exits"] or 0
            }

    return jsonify({
        "labels": list(daily_data.keys()),

        "entries": [
            item["entries"] for item in daily_data.values()
        ],

        "exits": [
            item["exits"] for item in daily_data.values()
        ]
    })


# =========================================================
# PEAK PARKING HOURS
# =========================================================

@app.route("/api/analytics/peak-hours", methods=["GET"])
@staff_required
def get_peak_hours():

    with get_connection() as connection:

        rows = connection.execute("""
            SELECT
                CAST(strftime('%H', event_time) AS INTEGER) AS hour,
                COUNT(*) AS entries

            FROM parking_events

            WHERE event_type = 'ENTRY'

            GROUP BY strftime('%H', event_time)
            ORDER BY hour
        """).fetchall()

    hourly_data = [0] * 24

    for row in rows:

        hour = row["hour"]

        if hour is not None:
            hourly_data[hour] = row["entries"]

    labels = [
        datetime.strptime(f"{hour:02d}", "%H")
        .strftime("%I %p").lstrip("0")
        for hour in range(24)
    ]

    return jsonify({
        "labels": labels,
        "entries": hourly_data
    })


# =========================================================
# APPLICATION START
# =========================================================

if __name__ == "__main__":

    app.run(
        debug=False,
        host="127.0.0.1",
        port=5000
    )
