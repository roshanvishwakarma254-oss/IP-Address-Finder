from dotenv import load_dotenv
import os

load_dotenv()

from flask import (
    Flask,
    jsonify,
    request,
    send_from_directory,
    session
)

from flask_cors import CORS

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from functools import wraps

import os
import sys
import sqlite3
import subprocess
from datetime import datetime, timedelta
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle
)
from flask import send_file


# ============================================================
# PROJECT PATH
# ============================================================

BASE_DIR = os.path.dirname(
    os.path.dirname(
        os.path.abspath(__file__)
    )
)


if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)


# ============================================================
# IMPORTANT PATHS
# ============================================================
DATABASE_DIR = os.environ.get(
    "DATABASE_DIR",
    os.path.join(BASE_DIR, "Database")
)

DATABASE = os.path.join(
    DATABASE_DIR,
    "devices.db"
)

DASHBOARD_DIR = os.path.join(
    BASE_DIR,
    "Dashboard"
)

app = Flask(__name__)

SECRET_KEY = os.getenv("SECRET_KEY")
SCANNER_API_KEY = os.getenv("SCANNER_API_KEY")

if not SECRET_KEY or not SCANNER_API_KEY:
    raise RuntimeError(
        "SECRET_KEY and SCANNER_API_KEY must be configured."
    )

app.config["SECRET_KEY"] = SECRET_KEY

print("Flask SECRET_KEY configured:", bool(app.secret_key))


app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("COOKIE_SECURE", "false").lower() == "true"

CORS(app)


# ============================================================
# AUTHENTICATION
# ============================================================

def login_required(function):

    @wraps(function)
    def decorated_function(*args, **kwargs):

        if not session.get("logged_in"):

            return jsonify({
                "success": False,
                "message": "Authentication required"
            }), 401

        return function(*args, **kwargs)

    return decorated_function


def scanner_api_required(function):

    @wraps(function)
    def decorated_function(*args, **kwargs):

        api_key = request.headers.get(
            "X-API-Key"
        )

        if api_key != SCANNER_API_KEY:

            return jsonify({
                "success": False,
                "message": "Invalid scanner API key"
            }), 401

        return function(*args, **kwargs)

    return decorated_function


# ============================================================
# DATABASE CONNECTION
# ============================================================

def get_db_connection():

    connection = sqlite3.connect(
        DATABASE,
        timeout=30,
        check_same_thread=False
    )

    connection.row_factory = sqlite3.Row

    connection.execute(
        "PRAGMA busy_timeout = 30000"
    )

    connection.execute(
        "PRAGMA journal_mode = WAL"
    )

    return connection


# ============================================================
# INITIALIZE DATABASE
# ============================================================

def init_database():

    os.makedirs(
        DATABASE_DIR,
        exist_ok=True
    )

    connection = get_db_connection()

    cursor = connection.cursor()


    # ========================================================
    # DEVICES
    # ========================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS devices (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            ip TEXT UNIQUE NOT NULL,

            mac TEXT,

            hostname TEXT,

            status TEXT,

            first_seen TEXT,

            last_seen TEXT
        )
    """)




    # ========================================================
    # SECURITY ALERTS
    # ========================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS security_alerts (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            alert_type TEXT NOT NULL,

            message TEXT NOT NULL,

            ip TEXT,

            created_at TEXT NOT NULL
        )
    """)


    # ========================================================
    # KNOWN DEVICES
    # ========================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS known_devices (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            ip TEXT UNIQUE NOT NULL,

            mac TEXT,

            hostname TEXT,

            added_at TEXT NOT NULL
        )
    """)


    # ========================================================
    # SCAN STATE
    # ========================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS scan_state (

            id INTEGER PRIMARY KEY CHECK(id = 1),

            status TEXT,

            started_at TEXT,

            finished_at TEXT,

            agent_ip TEXT,

            network TEXT
        )
    """)


    # ========================================================
    # USERS
    # ========================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            email TEXT UNIQUE NOT NULL,

            password_hash TEXT NOT NULL,

            created_at TEXT NOT NULL,

            last_login TEXT,

            failed_attempts INTEGER DEFAULT 0,

            locked_until TEXT
        )
    """)


    # ========================================================
    # LOGIN ACTIVITY
    # ========================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS login_activity (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            user_id INTEGER NOT NULL,

            login_time TEXT NOT NULL,

            ip_address TEXT,

            FOREIGN KEY (user_id)
            REFERENCES users(id)
        )
    """)


    # ========================================================
    # DEFAULT SCAN STATE
    # ========================================================

    cursor.execute("""
        INSERT OR IGNORE INTO scan_state
        (
            id,
            status,
            started_at,
            finished_at,
            agent_ip,
            network
        )
        VALUES
        (
            1,
            'Idle',
            NULL,
            NULL,
            NULL,
            NULL
        )
    """)
    # DEFAULT ADMIN USER

    admin_email = os.getenv(
        "ADMIN_EMAIL",
        "admin@gmail.com"
    ).strip().lower()

    admin_password = os.getenv("ADMIN_PASSWORD")

    if admin_password:

        cursor.execute(
            "SELECT id FROM users WHERE email = ?",
            (admin_email,)
        )

        existing_admin = cursor.fetchone()

        if not existing_admin:

            cursor.execute("""
                INSERT INTO users
                (
                    email,
                    password_hash,
                    created_at,
                    failed_attempts,
                    locked_until
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                admin_email,
                generate_password_hash(admin_password),
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                0,
                None
            ))
    else:
        print("WARNING: ADMIN_PASSWORD is not configured.")

    connection.commit()
    connection.close()
# ============================================================
# SCAN STATUS
# ============================================================

def get_scan_status():

    connection = get_db_connection()

    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            status,
            started_at,
            finished_at
        FROM scan_state
        WHERE id = 1
    """)

    row = cursor.fetchone()

    connection.close()


    if not row:

        return {
            "status": "Idle",
            "started_at": None,
            "finished_at": None
        }


    return {
        "status": row["status"],
        "started_at": row["started_at"],
        "finished_at": row["finished_at"]
    }


# ============================================================
# UPDATE SCAN STATUS
# ============================================================

def update_scan_status(status):

    connection = get_db_connection()

    cursor = connection.cursor()

    current_time = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )


    if status == "Scanning":

        cursor.execute("""
            UPDATE scan_state

            SET
                status = ?,
                started_at = ?,
                finished_at = NULL

            WHERE id = 1
        """, (
            status,
            current_time
        ))


    else:

        cursor.execute("""
            UPDATE scan_state

            SET
                status = ?,
                finished_at = ?

            WHERE id = 1
        """, (
            status,
            current_time
        ))


    connection.commit()

    connection.close()


# ============================================================
# SAVE SECURITY ALERT
# ============================================================

def save_security_alert(
    alert_type,
    message,
    ip=None
):

    connection = get_db_connection()

    cursor = connection.cursor()

    current_time = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )


    cursor.execute("""
        INSERT INTO security_alerts
        (
            alert_type,
            message,
            ip,
            created_at
        )
        VALUES (?, ?, ?, ?)
    """, (
        alert_type,
        message,
        ip,
        current_time
    ))


    connection.commit()

    connection.close()

# ============================================================
# BLOCK IP
# ============================================================

def block_ip(ip):

    try:

        rule_name = (
            f"IP Address Finder Block {ip}"
        )

        # Check whether the firewall rule already exists
        check_result = subprocess.run(
            [
                "netsh",
                "advfirewall",
                "firewall",
                "show",
                "rule",
                f"name={rule_name}"
            ],
            capture_output=True,
            text=True,
            timeout=10
        )

        if (
            check_result.returncode == 0
            and "Rule Name:" in check_result.stdout
        ):

            print(
                f"[ALREADY BLOCKED] {ip}"
            )

            return True

        # Create the firewall block rule
        result = subprocess.run(
            [
                "netsh",
                "advfirewall",
                "firewall",
                "add",
                "rule",
                f"name={rule_name}",
                "dir=in",
                "action=block",
                f"remoteip={ip}",
                "protocol=any"
            ],
            capture_output=True,
            text=True,
            timeout=10
        )

        if result.returncode == 0:

            print(
                f"[BLOCKED] Unknown device: {ip}"
            )

            return True

        print(
            f"[BLOCK FAILED] {ip}"
        )

        print(
            result.stderr or result.stdout
        )

        return False

    except Exception as error:

        print(
            f"[BLOCK ERROR] {ip}: {error}"
        )

        return False

# ============================================================
# SAVE DEVICES
# ============================================================

def save_devices(devices, agent_ip=None):

    connection = get_db_connection()
    cursor = connection.cursor()






    current_time = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    try:

        # ----------------------------------------------------
        # Mark all previous devices offline
        # ----------------------------------------------------

        cursor.execute("""
            UPDATE devices
            SET status = 'Offline'
        """)

        # ----------------------------------------------------
        # Process scanned devices
        # ----------------------------------------------------

        for device in devices:

            ip = device.get("ip")

            if not ip:
                continue

            # Ignore scanner's own IP
            if agent_ip and ip == agent_ip:
                continue

            mac = device.get("mac")
            hostname = device.get("hostname")
            scanned_status = device.get("status")


            # ------------------------------------------------
            # Check if device is known
            # ------------------------------------------------

            cursor.execute("""
                SELECT id
                FROM known_devices
                WHERE ip = ?
            """, (
                ip,
            ))

            known_device = cursor.fetchone()

            # ------------------------------------------------
            # Check existing device
            # ------------------------------------------------

            cursor.execute("""
                SELECT id
                FROM devices
                WHERE ip = ?
            """, (
                ip,
            ))

            existing_device = cursor.fetchone()

            # ------------------------------------------------
            # Existing device
            # ------------------------------------------------

            if existing_device:

                if known_device:
                    status = "Known"
                else:
                    status = "Online"

                cursor.execute("""
                    UPDATE devices
                    SET
                        mac = ?,
                        hostname = ?,
                        status = ?,
                        last_seen = ?
                    WHERE ip = ?
                """, (
                    mac,
                    hostname,
                    status,
                    current_time,
                    ip
                ))

            # ------------------------------------------------
            # New device
            # ------------------------------------------------

            else:

                if known_device:
                    status = "Known"
                else:
                    status = "Unknown"

                cursor.execute("""
                    INSERT INTO devices (
                        ip,
                        mac,
                        hostname,
                        status,
                        first_seen,
                        last_seen
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    ip,
                    mac,
                    hostname,
                    status,
                    current_time,
                    current_time
                ))

                # --------------------------------------------
                # Unknown device security alert
                # --------------------------------------------

                if not known_device:

                    blocked = block_ip(ip)

                    if blocked:

                        alert_message = (
                            "Unknown device detected "
                            f"and blocked: {ip}"
                        )

                    else:

                        alert_message = (
                            "Unknown device detected, "
                            f"but blocking failed: {ip}"
                        )

                    cursor.execute("""
                        INSERT INTO security_alerts (
                            alert_type,
                            message,
                            ip,
                            created_at
                        )
                        VALUES (?, ?, ?, ?)
                    """, (
                        "Unknown Device",
                        alert_message,
                        ip,
                        current_time
                    ))

        # ----------------------------------------------------
        # Save all changes
        # ----------------------------------------------------

        connection.commit()

    except Exception:

        connection.rollback()
        raise

    finally:

        connection.close()
# ============================================================
# GET ALL DEVICES
# ============================================================

def get_all_devices():

    connection = get_db_connection()

    cursor = connection.cursor()


    cursor.execute("""
        SELECT
            id,
            ip,
            mac,
            hostname,
            status,
            first_seen,
            last_seen
        FROM devices
        ORDER BY ip
    """)


    rows = cursor.fetchall()

    connection.close()


    devices = []


    for row in rows:

        devices.append({

            "id": row["id"],

            "ip": row["ip"],

            "mac": row["mac"],

            "hostname": row["hostname"],

            "status": row["status"],

            "first_seen": row["first_seen"],

            "last_seen": row["last_seen"]
        })


    return devices


# ============================================================
# GET DEVICES
# WEBSITE USER
# ============================================================

@app.route(
    "/api/devices",
    methods=["GET"]
)
@login_required
def get_devices():

    devices = get_all_devices()


    connection = get_db_connection()

    cursor = connection.cursor()


    cursor.execute("""
        SELECT
            agent_ip,
            network
        FROM scan_state
        WHERE id = 1
    """)


    scan_info = cursor.fetchone()

    connection.close()


    agent_ip = "Not available"

    detected_network = "Not available"


    if scan_info:

        agent_ip = (
            scan_info["agent_ip"]
            or "Not available"
        )

        detected_network = (
            scan_info["network"]
            or "Not available"
        )


    return jsonify({

        "success": True,

        "devices": devices,

        "agent_ip": agent_ip,

        "network": detected_network

    }), 200


# ============================================================
# POST DEVICES
# SCANNER AGENT
# ============================================================

@app.route(
    "/api/devices",
    methods=["POST"]
)
@scanner_api_required
def receive_devices():

    data = request.get_json()


    print(
        "\nReceived data:",
        data
    )


    if not data:

        return jsonify({

            "success": False,

            "message":
                "No device data received"

        }), 400


    devices = data.get(
        "devices"
    )


    if not isinstance(
        devices,
        list
    ):

        return jsonify({

            "success": False,

            "message":
                "Devices must be a list"

        }), 400


    agent_ip = data.get(
        "agent_ip",
        "Not available"
    )


    detected_network = data.get(
        "network",
        "Not available"
    )


    try:

        # ----------------------------------------------------
        # Set scanning status
        # ----------------------------------------------------

        update_scan_status(
            "Scanning"
        )


        # ----------------------------------------------------
        # Save devices
        # ----------------------------------------------------

        save_devices(devices, agent_ip)

        # ----------------------------------------------------
        # Update scan information
        # ----------------------------------------------------

        connection = get_db_connection()

        cursor = connection.cursor()


        cursor.execute("""
            UPDATE scan_state

            SET
                agent_ip = ?,
                network = ?

            WHERE id = 1
        """, (
            agent_ip,
            detected_network
        ))


        connection.commit()

        connection.close()


        # ----------------------------------------------------
        # Mark scan completed
        # ----------------------------------------------------

        update_scan_status(
            "Completed"
        )


        # ----------------------------------------------------
        # Get updated devices
        # ----------------------------------------------------

        all_devices = get_all_devices()


        print(
            "Agent IP:",
            agent_ip
        )


        print(
            "Detected Network:",
            detected_network
        )


        print(
            "Devices received:",
            len(devices)
        )


        print(
            "Total devices in database:",
            len(all_devices)
        )


        return jsonify({

            "success": True,

            "count": len(all_devices),

            "devices": all_devices,

            "agent_ip": agent_ip,

            "network": detected_network

        }), 200


    except Exception as error:

        print(
            "\nERROR in /api/devices:"
        )


        print(error)


        try:

            update_scan_status(
                "Failed"
            )

        except Exception:

            pass


        return jsonify({

            "success": False,

            "message": str(error)

        }), 500


# ============================================================
# START SCAN
# ============================================================

@app.route("/api/scan", methods=["POST"])
@login_required
def start_scan():

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute("""
            SELECT status FROM scan_state WHERE id = 1
        """)
        row = cursor.fetchone()

        if row and row["status"] in ("Requested", "Scanning"):
            return jsonify({
                "success": False,
                "message": "A scan is already pending or running."
            }), 409

        cursor.execute("""
            UPDATE scan_state
            SET status = 'Requested',
                started_at = NULL,
                finished_at = NULL
            WHERE id = 1
        """)

        connection.commit()

        return jsonify({
            "success": True,
            "message": "Scan request queued successfully."
        }), 200

    except Exception as error:
        connection.rollback()
        return jsonify({
            "success": False,
            "message": str(error)
        }), 500

    finally:
        connection.close()

        # ============================================================
# CHECK SCAN REQUEST
# ============================================================

@app.route("/api/scan-request", methods=["GET"])
@scanner_api_required
def get_scan_request():

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute("""
            UPDATE scan_state
            SET status = 'Scanning',
                started_at = CURRENT_TIMESTAMP,
                finished_at = NULL
            WHERE id = 1 AND status = 'Requested'
        """)

        requested = cursor.rowcount == 1
        connection.commit()

        return jsonify({
            "success": True,
            "scan_requested": requested
        }), 200

    except Exception as error:
        connection.rollback()

        return jsonify({
            "success": False,
            "message": str(error)
        }), 500

    finally:
        connection.close()

    # ============================================================
# SCAN FAILURE REPORT
# ============================================================

@app.route("/api/scan-failed", methods=["POST"])
@scanner_api_required
def scan_failed():

    data = request.get_json(silent=True) or {}
    error_message = str(data.get("message", "Scanner failed"))[:500]

    try:
        update_scan_status("Failed")

        print("\n[!] Scanner reported failure:", error_message)

        return jsonify({
            "success": True,
            "message": "Scan failure recorded."
        }), 200

    except Exception as error:
        print("\nCould not update scan failure:", error)

        return jsonify({
            "success": False,
            "message": "Could not update scan status."
        }), 500

# ============================================================
# GET SCAN STATUS
# ============================================================

@app.route(
    "/api/scan-status",
    methods=["GET"]
)
@login_required
def scan_status():

    return jsonify({

        "success": True,

        **get_scan_status()

    }), 200


# ============================================================
# SECURITY ALERTS
# ============================================================

@app.route(
    "/api/security-alerts",
    methods=["GET"]
)
@login_required
def get_security_alerts():

    connection = get_db_connection()

    cursor = connection.cursor()


    cursor.execute("""
        SELECT
            id,
            alert_type,
            message,
            ip,
            created_at

        FROM security_alerts

        ORDER BY id DESC
    """)


    rows = cursor.fetchall()

    connection.close()


    alerts = []


    for row in rows:

        alerts.append({

            "id": row["id"],

            "alert_type":
                row["alert_type"],

            "message":
                row["message"],

            "ip":
                row["ip"],

            "created_at":
                row["created_at"]
        })


    return jsonify({

        "success": True,

        "alerts": alerts

    }), 200


# ============================================================
# LOGIN
# ============================================================

@app.route(
    "/api/login",
    methods=["POST"]
)
def login():

    data = request.get_json() or {}


    email = data.get(
        "email",
        ""
    ).strip()


    password = data.get(
        "password",
        ""
    )


    connection = get_db_connection()

    cursor = connection.cursor()


    cursor.execute("""
        SELECT
            id,
            email,
            password_hash,
            failed_attempts,
            locked_until

        FROM users

        WHERE email = ?
    """, (
        email,
    ))


    user = cursor.fetchone()


    # ========================================================
    # CHECK ACCOUNT LOCKOUT
    # ========================================================

    if user and user["locked_until"]:

        current_time = datetime.now()


        locked_until = datetime.strptime(
            user["locked_until"],
            "%Y-%m-%d %H:%M:%S"
        )


        if current_time < locked_until:

            connection.close()


            remaining_seconds = int(
                (
                    locked_until -
                    current_time
                ).total_seconds()
            )


            remaining_minutes = max(
                1,
                (
                    remaining_seconds + 59
                ) // 60
            )


            return jsonify({

                "success": False,

                "message":
                    "Account temporarily locked. "
                    f"Try again in "
                    f"{remaining_minutes} minute(s)."

            }), 403


        # ----------------------------------------------------
        # Lockout expired
        # ----------------------------------------------------

        cursor.execute("""
            UPDATE users

            SET
                failed_attempts = 0,
                locked_until = NULL

            WHERE id = ?
        """, (
            user["id"],
        ))


        connection.commit()


    # ========================================================
    # CHECK PASSWORD
    # ========================================================

    if user and check_password_hash(
        user["password_hash"],
        password
    ):

        current_time = datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )


        # ----------------------------------------------------
        # Reset failed attempts
        # ----------------------------------------------------

        cursor.execute("""
            UPDATE users

            SET
                failed_attempts = 0,
                locked_until = NULL,
                last_login = ?

            WHERE id = ?
        """, (
            current_time,
            user["id"]
        ))


        # ----------------------------------------------------
        # Create session
        # ----------------------------------------------------

        session["logged_in"] = True

        session["user_id"] = user["id"]

        session["user_email"] = user["email"]


        # ----------------------------------------------------
        # Save login activity
        # ----------------------------------------------------

        cursor.execute("""
            INSERT INTO login_activity
            (
                user_id,
                login_time,
                ip_address
            )
            VALUES (?, ?, ?)
        """, (
            user["id"],
            current_time,
            request.remote_addr
        ))


        connection.commit()

        connection.close()


        return jsonify({

            "success": True,

            "message":
                "Login successful"

        }), 200


    # ========================================================
    # WRONG PASSWORD
    # ========================================================

    if user:

        failed_attempts = (
            user["failed_attempts"] or 0
        ) + 1


        # ----------------------------------------------------
        # Lock account after 5 failures
        # ----------------------------------------------------

        if failed_attempts >= 5:

            locked_until = (
                datetime.now()
                +
                timedelta(minutes=5)
            ).strftime(
                "%Y-%m-%d %H:%M:%S"
            )


            cursor.execute("""
                UPDATE users

                SET
                    failed_attempts = ?,
                    locked_until = ?

                WHERE id = ?
            """, (
                failed_attempts,
                locked_until,
                user["id"]
            ))


            connection.commit()

            connection.close()


            return jsonify({

                "success": False,

                "message":
                    "Too many failed attempts. "
                    "Account locked for 5 minutes."

            }), 403


        # ----------------------------------------------------
        # Save failed attempt
        # ----------------------------------------------------

        cursor.execute("""
            UPDATE users

            SET
                failed_attempts = ?

            WHERE id = ?
        """, (
            failed_attempts,
            user["id"]
        ))


        connection.commit()

        connection.close()


        remaining_attempts = (
            5 - failed_attempts
        )


        return jsonify({

            "success": False,

            "message":
                "Invalid email or password. "
                f"{remaining_attempts} "
                "attempt(s) remaining."

        }), 401


    connection.close()


    return jsonify({

        "success": False,

        "message":
            "Invalid email or password"

    }), 401


# ============================================================
# LOGIN HISTORY
# ============================================================

@app.route(
    "/api/login-history",
    methods=["GET"]
)
@login_required
def login_history():

    connection = get_db_connection()

    cursor = connection.cursor()


    cursor.execute("""
        SELECT
            login_activity.id,
            users.email,
            login_activity.login_time,
            login_activity.ip_address

        FROM login_activity

        JOIN users

        ON login_activity.user_id =
           users.id

        ORDER BY
            login_activity.login_time DESC
    """)


    rows = cursor.fetchall()

    connection.close()


    history = []


    for row in rows:

        history.append({

            "id":
                row["id"],

            "email":
                row["email"],

            "login_time":
                row["login_time"],

            "ip_address":
                row["ip_address"]
        })


    return jsonify({

        "success": True,

        "login_history":
            history

    }), 200



# ============================================================
# EXPORT SECURITY REPORT
# ============================================================

@app.route("/api/export-report", methods=["GET"])
@login_required
def export_security_report():

    connection = get_db_connection()

    try:
        cursor = connection.cursor()

        # Get device information
        cursor.execute("""
            SELECT ip, mac, hostname, status, first_seen, last_seen
            FROM devices
            ORDER BY ip
        """)
        devices = cursor.fetchall()

        # Get security alerts
        cursor.execute("""
            SELECT alert_type, message, ip, created_at
            FROM security_alerts
            ORDER BY id DESC
        """)
        alerts = cursor.fetchall()

        # Get network and scan information
        cursor.execute("""
            SELECT agent_ip, network, status, started_at, finished_at
            FROM scan_state
            WHERE id = 1
        """)
        scan = cursor.fetchone()

    finally:
        connection.close()

    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        title="IP Address Finder Security Report"
    )

    styles = getSampleStyleSheet()
    story = []

    def safe(value):
        return escape(str(value if value is not None else "N/A"))

    story.append(
        Paragraph("IP Address Finder &amp; Security Report", styles["Title"])
    )
    story.append(
        Paragraph(
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            styles["Normal"]
        )
    )
    story.append(Spacer(1, 15))

    story.append(Paragraph("Network Information", styles["Heading2"]))

    network_data = [
        ["Field", "Value"],
        ["Scanner IP", safe(scan["agent_ip"] if scan else None)],
        ["Network", safe(scan["network"] if scan else None)],
        ["Scan Status", safe(scan["status"] if scan else None)],
        ["Scan Started", safe(scan["started_at"] if scan else None)],
        ["Scan Finished", safe(scan["finished_at"] if scan else None)],
    ]

    network_table = Table(network_data, colWidths=[130, 400], repeatRows=1)
    network_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2937")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))

    story.append(network_table)
    story.append(Spacer(1, 15))

    story.append(Paragraph("Device Summary", styles["Heading2"]))

    statuses = [row["status"] for row in devices]

    summary_data = [
        ["Total Devices", "Online", "Offline", "Known", "Unknown"],
        [
            str(len(devices)),
            str(statuses.count("Online")),
            str(statuses.count("Offline")),
            str(statuses.count("Known")),
            str(statuses.count("Unknown")),
        ]
    ]

    summary_table = Table(summary_data, repeatRows=1)
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2937")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))

    story.append(summary_table)
    story.append(Spacer(1, 15))

    story.append(Paragraph("Device Details", styles["Heading2"]))

    device_data = [[
        "IP Address", "MAC Address", "Hostname",
        "Status", "First Seen", "Last Seen"
    ]]

    for device in devices:
        device_data.append([
            safe(device["ip"]),
            safe(device["mac"]),
            Paragraph(safe(device["hostname"]), styles["Normal"]),
            safe(device["status"]),
            safe(device["first_seen"]),
            safe(device["last_seen"]),
        ])

    device_table = Table(
        device_data,
        colWidths=[95, 105, 130, 65, 120, 120],
        repeatRows=1
    )
    device_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2937")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, colors.HexColor("#f3f4f6")]),
    ]))

    story.append(device_table)
    story.append(Spacer(1, 15))

    story.append(Paragraph("Security Alerts", styles["Heading2"]))

    alert_data = [["Type", "Message", "IP Address", "Time"]]

    for alert in alerts:
        alert_data.append([
            Paragraph(safe(alert["alert_type"]), styles["Normal"]),
            Paragraph(safe(alert["message"]), styles["Normal"]),
            safe(alert["ip"]),
            safe(alert["created_at"]),
        ])

    alert_table = Table(
        alert_data,
        colWidths=[120, 350, 120, 130],
        repeatRows=1
    )
    alert_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2937")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, colors.HexColor("#f3f4f6")]),
    ]))

    story.append(alert_table)

    document.build(story)
    buffer.seek(0)

    return send_file(
        buffer,
        mimetype="application/pdf",
        as_attachment=True,
        download_name="IP_Address_Finder_Security_Report.pdf"
    )


# ============================================================
# LOGOUT
# ============================================================

@app.route(
    "/api/logout",
    methods=["POST"]
)
def logout():

    session.clear()


    return jsonify({

        "success": True,

        "message":
            "Logged out successfully"

    }), 200


# ============================================================
# APPROVE DEVICE
# ============================================================

@app.route(
    "/api/devices/<path:ip>/approve",
    methods=["POST"]
)
@login_required
def approve_device(ip):

    connection = get_db_connection()

    cursor = connection.cursor()


    cursor.execute("""
        SELECT
            ip,
            mac,
            hostname

        FROM devices

        WHERE ip = ?
    """, (
        ip,
    ))


    device = cursor.fetchone()


    if not device:

        connection.close()


        return jsonify({

            "success": False,

            "message":
                "Device not found"

        }), 404


    current_time = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )




    # --------------------------------------------------------
    # Add device to known devices
    # --------------------------------------------------------

    cursor.execute("""
        INSERT OR REPLACE INTO known_devices
        (
            ip,
            mac,
            hostname,
            added_at
        )
        VALUES (?, ?, ?, ?)
    """, (
        device["ip"],
        device["mac"],
        device["hostname"],
        current_time
    ))


    # --------------------------------------------------------
    # Update device status
    # --------------------------------------------------------

    cursor.execute("""
        UPDATE devices

        SET
            status = 'Known'

        WHERE ip = ?
    """, (
        ip,
    ))


    connection.commit()

    connection.close()


    return jsonify({

        "success": True,

        "message":
            f"Device {ip} approved successfully"

    }), 200


# ============================================================
# HOME
# ============================================================


@app.route("/")
def home():

    return send_from_directory(
         DASHBOARD_DIR,
        "index.html"
    )


# ============================================================
# DASHBOARD FILES
# ============================================================

@app.route(
    "/<path:filename>"
)
def dashboard_files(filename):

    return send_from_directory(
        DASHBOARD_DIR,
        filename
    )


# ============================================================
# START SERVER
# ============================================================

init_database()
if __name__ == "__main__":


    print(
        "\n===================================="
    )

    print(
        "IP ADDRESS FINDER SERVER"
    )

    print(
        "===================================="
    )


    print(
        "\nProject root:"
    )

    print(
        BASE_DIR
    )


    print(
        "\nDatabase:"
    )

    print(
        DATABASE
    )


    print(
        "\nDashboard:"
    )

    print(
        DASHBOARD_DIR
    )


    print(
        "\nTesting Agent import..."
    )


    try:

        from Agent.scanner import run_one_scan

        print(
            "Agent import: OK"
        )


    except Exception as error:

        print(
            "Agent import FAILED:"
        )

        print(error)


    print(
        "\nServer running on:"
    )

    print(
        "http://localhost:5000"
    )


    print(
        "====================================\n"
    )


    if __name__ == "__main__":
     app.run(
        host="0.0.0.0",
        port=5000,
        debug=False
    )