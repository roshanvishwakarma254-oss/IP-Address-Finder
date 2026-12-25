// =====================================================
// DEVICE PAGE - LOGIN PROTECTION
// =====================================================

if (sessionStorage.getItem("isLoggedIn") !== "true") {
    window.location.href = "index.html";
}


// =====================================================
// API CONFIGURATION
// =====================================================



let allDevices = [];


const API_URL = "";


// =====================================================
// LOAD DEVICES FROM SERVER
// =====================================================

async function loadDevices() {

    tableBody = document.getElementById("devices-table-body");

    try {

        tableBody.innerHTML = `
            <tr>
                <td colspan="6" class="loading-row">
                    Loading devices...
                </td>
            </tr>
        `;

        const response = await fetch(`${API_URL}/api/devices`);

        if (!response.ok) {
            throw new Error("Server error: " + response.status);
        }

        const data = await response.json();

        console.log("Devices API response:", data);

        allDevices = data.devices || [];

        updateStatistics(allDevices);

        displayDevices(allDevices);

    } catch (error) {

        console.error("Device loading error:", error);

        tableBody.innerHTML = `
            <tr>
                <td colspan="6" class="error-row">
                    ⚠️ Unable to connect to server
                </td>
            </tr>
        `;

        updateStatistics([]);

    }
}


// =====================================================
// UPDATE STATISTICS
// =====================================================

function updateStatistics(devices) {

    const total = devices.length;

    const online = devices.filter(
        device => device.status === "Online"
    ).length;

    const offline = devices.filter(
        device => device.status === "Offline"
    ).length;

    const unknown = devices.filter(
        device => device.status === "Unknown"
    ).length;


    document.getElementById("total-devices").textContent = total;

    document.getElementById("online-devices").textContent = online;

    document.getElementById("offline-devices").textContent = offline;

    document.getElementById("unknown-devices").textContent = unknown;
}


// =====================================================
// DISPLAY DEVICES
// =====================================================

function displayDevices(devices) {

    const tableBody =
        document.getElementById("devices-table-body");

    tableBody.innerHTML = "";


    if (devices.length === 0) {

        tableBody.innerHTML = `
            <tr>
                <td colspan="6" class="empty-row">

                    <div class="empty-icon">
                        💻
                    </div>

                    <strong>No devices found</strong>

                    <span>
                        Run a network scan to discover devices.
                    </span>

                </td>
            </tr>
        `;

        return;
    }


    devices.forEach(device => {

        const row = document.createElement("tr");


        // -----------------------------
        // Status badge
        // -----------------------------

        let statusClass = "status-unknown";

        if (device.status === "Online") {
            statusClass = "status-online";
        }

        else if (device.status === "Known") {
            statusClass = "status-known";
        }

        else if (device.status === "Offline") {
            statusClass = "status-offline";
        }


        // -----------------------------
        // Action
        // -----------------------------

        let actionHTML = `
            <span class="no-action">—</span>
        `;


        if (device.status === "Unknown") {

            actionHTML = `
                <button
                    class="approve-btn"
                    onclick="approveDevice('${escapeValue(device.ip)}')"
                >
                    ✓ Approve
                </button>
            `;

        }

        else if (device.status === "Known") {

            actionHTML = `
                <span class="approved-label">
                    ✓ Approved
                </span>
            `;

        }


        // -----------------------------
        // Table row
        // -----------------------------

        row.innerHTML = `

            <td>
                <span class="ip-address">
                    ${escapeHTML(device.ip)}
                </span>
            </td>

            <td>
                ${escapeHTML(device.mac || "Unknown")}
            </td>

            <td>
                ${escapeHTML(device.hostname || "Unknown")}
            </td>

            <td>

                <span class="status-badge ${statusClass}">

                    <span class="status-dot"></span>

                    ${escapeHTML(device.status || "Unknown")}

                </span>

            </td>

            <td>
                ${escapeHTML(device.last_seen || "-")}
            </td>

            <td class="action-cell">
                ${actionHTML}

                 <button
                     class="history-btn"
                     onclick="showDeviceHistory('${escapeValue(device.ip)}')"
                >
        📜 History
    </button>
</td>

        `;


        tableBody.appendChild(row);

    });

}


// =====================================================
// SEARCH DEVICES
// =====================================================

function filterDevices() {

    const searchInput =
        document.getElementById("device-search");

    const searchText =
        searchInput.value.toLowerCase().trim();


    const filteredDevices = allDevices.filter(device => {

        const ip =
            (device.ip || "").toLowerCase();

        const mac =
            (device.mac || "").toLowerCase();

        const hostname =
            (device.hostname || "").toLowerCase();


        return (
            ip.includes(searchText) ||
            mac.includes(searchText) ||
            hostname.includes(searchText)
        );

    });


    displayDevices(filteredDevices);
}


// =====================================================
// STATUS FILTER
// =====================================================

function filterByStatus() {

    const selectedStatus =
        document.getElementById("status-filter").value;


    if (selectedStatus === "All") {

        displayDevices(allDevices);

        return;
    }


    const filteredDevices =
        allDevices.filter(
            device => device.status === selectedStatus
        );


    displayDevices(filteredDevices);
}


// =====================================================
// APPROVE UNKNOWN DEVICE
// =====================================================

async function approveDevice(ip) {

    try {

        const response = await fetch(
            `${API_URL}/api/devices/${encodeURIComponent(ip)}/approve`,
            {
                method: "POST"
            }
        );


        const data = await response.json();

        console.log("Approve response:", data);


        if (!response.ok || !data.success) {

            throw new Error(
                data.message || "Approval failed"
            );

        }


        alert("Device approved successfully.");


        // Reload devices
        await loadDevices();


    } catch (error) {

        console.error("Approve device error:", error);

        alert("Failed to approve device.");

    }

}


// =====================================================
// REFRESH BUTTON
// =====================================================

const refreshButton =
    document.getElementById("refresh-devices-btn");


if (refreshButton) {

    refreshButton.addEventListener(
        "click",
        async () => {

            refreshButton.disabled = true;

            refreshButton.textContent = "⏳ Loading...";


            await loadDevices();


            refreshButton.disabled = false;

            refreshButton.textContent = "↻ Refresh";

        }
    );

}


// =====================================================
// SEARCH EVENT
// =====================================================

const searchInput =
    document.getElementById("device-search");


if (searchInput) {

    searchInput.addEventListener(
        "input",
        filterDevices
    );

}


// =====================================================
// STATUS FILTER EVENT
// =====================================================

const statusFilter =
    document.getElementById("status-filter");


if (statusFilter) {

    statusFilter.addEventListener(
        "change",
        filterByStatus
    );

}


// =====================================================
// INITIAL LOAD
// =====================================================

loadDevices();


// =====================================================
// AUTOMATIC REFRESH
// =====================================================

setInterval(() => {

    loadDevices();

}, 5000);


// =====================================================
// SECURITY HELPERS
// =====================================================

function escapeHTML(value) {

    return String(value ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");

}


function escapeValue(value) {

    return String(value ?? "")
        .replace(/'/g, "\\'");

}

// =====================================================
// LOAD DEVICE HISTORY
// =====================================================

async function loadDeviceHistory(ip) {

    try {

        const response = await fetch(
            `${API_URL}/api/device-history/${encodeURIComponent(ip)}`
        );

        if (!response.ok) {
            throw new Error("History API error");
        }

        const data = await response.json();

        console.log("Device history:", data);

        return data.history || [];

    } catch (error) {

        console.error("Device history error:", error);

        return [];
    }
}

// =====================================================
// SHOW DEVICE HISTORY
// =====================================================

async function showDeviceHistory(ip) {

    const history = await loadDeviceHistory(ip);

    if (history.length === 0) {

        alert(`No history found for ${ip}.`);

        return;
    }

    let historyText = `Device History: ${ip}\n\n`;

    history.forEach(record => {

        historyText +=
            `${record.detected_at} | ` +
            `${record.status || "Unknown"} | ` +
            `${record.hostname || "Unknown"}\n`;

    });

    alert(historyText);
}