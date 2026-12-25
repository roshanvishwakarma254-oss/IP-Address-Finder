
const API_URL = "";

// ==========================================
// LOAD DEVICE DATA
// ==========================================

async function loadScannerData() {
    try {
        console.log("Loading scanner data...");

        const response = await fetch(`${API_URL}/api/devices`);

        if (!response.ok) {
            throw new Error(`Devices API error: ${response.status}`);
        }

        const data = await response.json();

        const devices = Array.isArray(data)
            ? data
            : (Array.isArray(data.devices) ? data.devices : []);

        document.getElementById("devices-found").textContent =
            devices.length;

        document.getElementById("agent-ip").textContent =
            data.agent_ip || "Not available";

        document.getElementById("detected-network").textContent =
            data.network || "Not available";

        // Last scan time
        const scanTimes = devices
            .map(device => device.last_seen)
            .filter(Boolean)
            .sort((a, b) => new Date(b) - new Date(a));

        document.getElementById("last-scan").textContent =
            scanTimes.length > 0 ? scanTimes[0] : "No scans yet";

        // Device table
        const tableBody = document.getElementById(
            "scanner-devices-body"
        );

        tableBody.innerHTML = "";

        if (devices.length === 0) {
            tableBody.innerHTML = `
                <tr>
                    <td colspan="4">No devices found.</td>
                </tr>
            `;
            return;
        }

        devices.forEach(device => {
            const row = document.createElement("tr");

            const values = [
                device.ip || "Unknown",
                device.hostname || "Unknown",
                device.status || "Unknown",
                device.last_seen || "Unknown"
            ];

            values.forEach(value => {
                const cell = document.createElement("td");
                cell.textContent = value;
                row.appendChild(cell);
            });

            tableBody.appendChild(row);
        });

        applyDeviceFilter();

        console.log("Scanner data loaded:", devices.length);

    } catch (error) {
        console.error("Scanner page error:", error);

        document.getElementById("scanner-status").textContent =
            "Unable to load scanner data";

        document.getElementById("devices-found").textContent = "0";
    }
}

// ==========================================
// DEVICE SEARCH FILTER
// ==========================================

function applyDeviceFilter() {
    const searchInput = document.getElementById("device-search");
    const tableBody = document.getElementById("scanner-devices-body");

    if (!searchInput || !tableBody) return;

    const searchText = searchInput.value.toLowerCase().trim();

    const rows = tableBody.querySelectorAll("tr");

    rows.forEach(row => {
        const rowText = row.textContent.toLowerCase();

        row.style.display = rowText.includes(searchText)
            ? ""
            : "none";
    });
}

// ==========================================
// SCANNER STATUS
// ==========================================

async function loadScanStatus() {
    try {
        const response = await fetch(`${API_URL}/api/scan-status`);

        if (!response.ok) {
            throw new Error(`Status API error: ${response.status}`);
        }

        const data = await response.json();
        const statusElement = document.getElementById("scanner-status");

        if (!statusElement) return null;

        const status = data.status || "Idle";

        const statusLabels = {
            Idle: "Ready to scan",
            Requested: "Waiting for scanner...",
            Scanning: "Scanning network...",
            Completed: "Scan Complete",
            Failed: "Scan Failed"
        };

        statusElement.textContent = statusLabels[status] || status;

        statusElement.classList.toggle(
            "scan-running",
            status === "Requested" || status === "Scanning"
        );

        statusElement.classList.toggle(
            "scan-complete",
            status === "Completed"
        );

        return status;

    } catch (error) {
        console.error("Status error:", error);
        return null;
    }
}

// ==========================================
// START SCAN
// ==========================================

async function startNetworkScan() {
    const scanButton = document.getElementById("scan-btn");
    const statusElement = document.getElementById("scanner-status");

    if (!scanButton) return;

    try {
        scanButton.disabled = true;
        scanButton.textContent = "Starting scan...";

        const response = await fetch(`${API_URL}/api/scan`, {
            method: "POST"
        });

        const data = await response.json();

        if (!response.ok || !data.success) {
            throw new Error(data.message || "Could not start scan");
        }

        statusElement.textContent = "Waiting for scanner...";

        // Wait for the scanner to finish
        let attempts = 0;
        let finalStatus = null;

        while (attempts < 100) {
            await new Promise(resolve => setTimeout(resolve, 3000));

            finalStatus = await loadScanStatus();

            if (finalStatus === "Completed" || finalStatus === "Failed") {
                break;
            }

            attempts++;
        }

        await loadScannerData();
        await loadScanStatus();

        if (attempts >= 100) {
            statusElement.textContent =
                "Scan is taking longer than expected.";
        }

    } catch (error) {
        console.error("Scan error:", error);

        statusElement.textContent = "Scan error: " + error.message;

    } finally {
        scanButton.disabled = false;
        scanButton.textContent = "Scan Now";
    }
}

// ==========================================
// INITIALIZE DASHBOARD
// ==========================================

document.addEventListener("DOMContentLoaded", () => {
    const scanButton = document.getElementById("scan-btn");
    const searchInput = document.getElementById("device-search");

    if (scanButton) {
        scanButton.addEventListener("click", startNetworkScan);
    }

    if (searchInput) {
        searchInput.addEventListener("input", applyDeviceFilter);
    }

    loadScannerData();
    loadScanStatus();

    // Refresh dashboard every 5 seconds
    setInterval(() => {
        loadScannerData();
        loadScanStatus();
    }, 5000);
});
