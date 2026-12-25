
import time
import requests
import socket
import ipaddress
import subprocess
import re
import sqlite3
import os

from dotenv import load_dotenv

load_dotenv()

from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed


# =========================================
# PROJECT CONFIGURATION
# =========================================

BASE_DIR = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

DATABASE = os.path.join(
    BASE_DIR,
    "Database",
    "devices.db"
)

# =========================================
# SERVER CONFIGURATION
# =========================================

SERVER_URL = os.getenv(
    "SERVER_URL",
    "http://127.0.0.1:5000/api/devices"
)

SCAN_REQUEST_URL = os.getenv(
    "SCAN_REQUEST_URL",
    "http://127.0.0.1:5000/api/scan-request"
)

SCAN_FAILED_URL = os.getenv(
    "SCAN_FAILED_URL",
    "http://127.0.0.1:5000/api/scan-failed"
)

SCANNER_API_KEY = os.getenv("SCANNER_API_KEY")

if not SCANNER_API_KEY:
    raise RuntimeError("SCANNER_API_KEY is not configured.")

MAX_WORKERS = 50


# =========================================
# REPORT SCAN FAILURE
# =========================================

def report_scan_failure(error):

    try:
        response = requests.post(
            SCAN_FAILED_URL,
            headers={
                "X-API-Key": SCANNER_API_KEY
            },
            json={
                "message": str(error)[:500]
            },
            timeout=10
        )

        response.raise_for_status()

        print("[+] Scan failure reported to server.")

    except requests.RequestException as report_error:

        print("[!] Could not report scan failure:")
        print(report_error)


# =========================================
# 1. DATABASE INITIALIZATION
# =========================================

def init_scan_state():

    os.makedirs(os.path.dirname(DATABASE), exist_ok=True)

    connection = sqlite3.connect(DATABASE)

    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS scan_state (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            status TEXT NOT NULL,
            started_at TEXT,
            finished_at TEXT
        )
    """)

    cursor.execute("""
        INSERT OR IGNORE INTO scan_state
        (id, status, started_at, finished_at)
        VALUES (1, 'Idle', NULL, NULL)
    """)

    connection.commit()
    connection.close()


# =========================================
# 2. GET SCAN STATUS
# =========================================

def get_scan_status():

    connection = sqlite3.connect(DATABASE)

    connection.row_factory = sqlite3.Row

    cursor = connection.cursor()

    cursor.execute("""
        SELECT status
        FROM scan_state
        WHERE id = 1
    """)

    row = cursor.fetchone()

    connection.close()

    if row:
        return row["status"]

    return "Idle"


# =========================================
# 3. UPDATE SCAN STATUS
# =========================================

def update_scan_status(status):

    connection = sqlite3.connect(DATABASE)

    cursor = connection.cursor()

    current_time = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    if status == "Scanning":

        cursor.execute("""
            UPDATE scan_state
            SET status = ?,
                started_at = ?,
                finished_at = NULL
            WHERE id = 1
        """, (status, current_time))

    else:

        cursor.execute("""
            UPDATE scan_state
            SET status = ?,
                finished_at = ?
            WHERE id = 1
        """, (status, current_time))

    connection.commit()
    connection.close()


# Initialize database
init_scan_state()


# =========================================
# 4. GET LOCAL NETWORK
# =========================================

def get_local_network():

    temp_socket = socket.socket(
        socket.AF_INET,
        socket.SOCK_DGRAM
    )

    try:

        # Identify the local IPv4 interface
        temp_socket.connect(("8.8.8.8", 80))

        local_ip = temp_socket.getsockname()[0]

    finally:

        temp_socket.close()

    # Your current subnet mask is 255.255.255.0
    # Therefore, your current network uses /24.

    network = ipaddress.IPv4Network(
        f"{local_ip}/24",
        strict=False
    )

    return local_ip, network


# =========================================
# 5. CHECK DEVICE ONLINE STATUS
# =========================================

def check_device(ip):

    ip = str(ip)

    try:

        result = subprocess.run(
            ["ping", "-n", "1", "-w", "700", ip],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=3
        )

        if result.returncode == 0:
            return ip

    except (subprocess.TimeoutExpired, OSError):

        pass

    return None


# =========================================
# 6. GET MAC ADDRESS
# =========================================

def get_mac_address(ip):

    try:

        result = subprocess.run(
            ["arp", "-a", str(ip)],
            capture_output=True,
            text=True,
            timeout=3
        )

        output = result.stdout

        match = re.search(
            r"([0-9a-fA-F]{2}(?:-[0-9a-fA-F]{2}){5})",
            output
        )

        if match:
            return match.group(1).upper()

    except (subprocess.TimeoutExpired, OSError):

        pass

    return "Unknown"


# =========================================
# 7. GET HOSTNAME
# =========================================

def get_hostname(ip):

    try:

        hostname = socket.gethostbyaddr(str(ip))[0]

        return hostname

    except (socket.herror, socket.gaierror, OSError):

        return "Unknown"


# =========================================
# 8. GET DEVICE INFORMATION
# =========================================

def get_device_info(ip):

    mac = get_mac_address(ip)

    hostname = get_hostname(ip)

    device = {

        "ip": str(ip),

        "mac": mac,

        "hostname": hostname,

        "status": "Online"

    }

    return device


# =========================================
# 9. DISCOVER NETWORK DEVICES
# =========================================

def discover_devices(network):

    print("\nScanning authorized network...")

    print(f"Network: {network}\n")

    devices = []

    hosts = list(network.hosts())

    with ThreadPoolExecutor(
        max_workers=MAX_WORKERS
    ) as executor:

        futures = {

            executor.submit(check_device, ip): ip

            for ip in hosts

        }

        completed = 0

        for future in as_completed(futures):

            completed += 1

            try:

                ip = future.result()

                if ip:

                    print(f"[+] Device found: {ip}")

                    device_info = get_device_info(ip)

                    devices.append(device_info)

            except Exception as error:

                print("Device check error:", error)

            if completed % 25 == 0:

                print(
                    f"Progress: {completed}/{len(hosts)}"
                )

    devices.sort(
        key=lambda device: ipaddress.IPv4Address(
            device["ip"]
        )
    )

    return devices


# =========================================
# 10. SEND DEVICES TO FLASK SERVER
# =========================================

def send_devices_to_server(
    devices,
    local_ip,
    network
):

    print("\nSending device information to server...")

    try:

        response = requests.post(

            SERVER_URL,

            headers={

                "X-API-Key": SCANNER_API_KEY

            },

            json={

                "devices": devices,

                "agent_ip": local_ip,

                "network": str(network)

            },

            timeout=10

        )

        print("\nServer status:", response.status_code)

        print("Server response:", response.text)

        if 200 <= response.status_code < 300:

            print("\n[+] Device information sent successfully.")

            return True

        else:

            print("\n[!] Server rejected the request.")

            return False

    except requests.RequestException as error:

        print("\n[!] Could not connect to Flask server.")

        print("Error:", error)

        return False


# =========================================
# 11. RUN ONE NETWORK SCAN
# =========================================

def run_one_scan():

    print("\nStarting network scan...")

    try:
        # Get local IP and network
        local_ip, network = get_local_network()

        print("\nAgent IP:", local_ip)
        print("Detected network:", network)

        # Discover devices
        devices = discover_devices(network)

        print("\n==============================")
        print("Devices found:", len(devices))
        print("==============================")

        # Display discovered devices
        for device in devices:
            print(
                f"IP: {device['ip']} | "
                f"MAC: {device['mac']} | "
                f"Hostname: {device['hostname']}"
            )

        # Upload scan results, including an empty list
        upload_success = send_devices_to_server(
            devices,
            local_ip,
            network
        )

        if not upload_success:
            raise RuntimeError(
                "Failed to upload scan results to server."
            )

        print("\n[+] Scan results uploaded successfully.")

        return devices
    except Exception as error:

        print("\nScanner error:", error)

        report_scan_failure(error)

        raise


# =========================================
# 12. CHECK REMOTE SCAN REQUEST
# =========================================

def check_scan_request():

    try:
        response = requests.get(
            SCAN_REQUEST_URL,
            headers={
                "X-API-Key": SCANNER_API_KEY
            },
            timeout=10
        )

        response.raise_for_status()

        data = response.json()

        return bool(data.get("scan_requested"))

    except requests.RequestException as error:
        print("\n[!] Could not check scan request:", error)
        return False

    except ValueError as error:
        print("\n[!] Invalid server response:", error)
        return False


# =========================================
# 13. MAIN PROGRAM
# =========================================

POLL_INTERVAL = 5

if __name__ == "__main__":

    print("==============================")
    print(" IP ADDRESS FINDER - AGENT ")
    print("==============================")

    print("\nAgent initialized successfully.")
    print("Waiting for dashboard scan requests...")

    while True:

        try:
            if check_scan_request():

                print("\n[+] Scan request received!")

                run_one_scan()

            else:

                print("\nNo scan request. Waiting...")

            time.sleep(POLL_INTERVAL)

        except KeyboardInterrupt:

            print("\n\nScanner stopped by user.")
            break

        except Exception as error:

            print("\nScanner error:", error)

            time.sleep(POLL_INTERVAL)
