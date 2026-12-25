// =====================================================
// IP ADDRESS FINDER & SECURITY PLATFORM
// Dashboard JavaScript
// =====================================================


// =====================================================
// LOGIN PROTECTION
// =====================================================

if (sessionStorage.getItem("isLoggedIn") !== "true") {
    window.location.href = "./index.html";
}


// =====================================================
// API CONFIGURATION
// =====================================================

const API_URL = "";


// =====================================================
// LOAD DASHBOARD / DEVICES
// =====================================================

async function loadDashboard() {

    try {

        const response = await fetch(
            `${API_URL}/api/devices`
        );

        if (!response.ok) {

            throw new Error(
                "Server error: " + response.status
            );

        }

        const data = await response.json();

        console.log(
            "Devices API response:",
            data
        );

        const devices = data.devices || [];


        // =================================================
        // UPDATE STATISTICS
        // =================================================

        const totalDevices =
            document.getElementById("total-devices");

        const onlineDevices =
            document.getElementById("online-devices");

        const offlineDevices =
            document.getElementById("offline-devices");

        const unknownDevices =
            document.getElementById("unknown-devices");


        if (totalDevices) {

            totalDevices.textContent =
                devices.length;

        }


        if (onlineDevices) {

            onlineDevices.textContent =
                devices.filter(
                    device =>
                        String(device.status || "").toLowerCase()
                        === "online"
                ).length;

        }


        if (offlineDevices) {

            offlineDevices.textContent =
                devices.filter(
                    device =>
                        String(device.status || "").toLowerCase()
                        === "offline"
                ).length;

        }


        if (unknownDevices) {

            unknownDevices.textContent =
                devices.filter(
                    device =>
                        String(device.status || "").toLowerCase()
                        === "unknown"
                ).length;

        }


        // =================================================
// DEVICE STATUS CHART
// =================================================

const onlineCount =
    devices.filter(
        device =>
            String(device.status || "").toLowerCase()
            === "online"
    ).length;

const offlineCount =
    devices.filter(
        device =>
            String(device.status || "").toLowerCase()
            === "offline"
    ).length;

const unknownCount =
    devices.filter(
        device =>
            String(device.status || "").toLowerCase()
            === "unknown"
    ).length;

const chartCanvas =
    document.getElementById("device-status-chart");

if (chartCanvas) {

    if (window.deviceStatusChart) {
        window.deviceStatusChart.destroy();
    }

    window.deviceStatusChart =
        new Chart(chartCanvas, {

            type: "doughnut",

            data: {
                labels: [
                    "Online",
                    "Offline",
                    "Unknown"
                ],

                datasets: [{
                    data: [
                        onlineCount,
                        offlineCount,
                        unknownCount
                    ]
                }]
            },

            options: {
                responsive: true,
                maintainAspectRatio: false
            }

        });
}


        // =================================================
        // DEVICE TABLE
        // =================================================

        const tableBody =
            document.getElementById(
                "devices-table-body"
            );


        if (!tableBody) {

            console.error(
                "Device table body not found."
            );

            return;

        }


        tableBody.innerHTML = "";


        // =================================================
        // NO DEVICES
        // =================================================

        if (devices.length === 0) {

            tableBody.innerHTML = `
                <tr>
                    <td colspan="7" class="empty-table">
                        No devices detected yet.
                    </td>
                </tr>
            `;

            return;

        }


        // =================================================
        // DISPLAY DEVICES
        // =================================================

        devices.forEach(device => {

            const row =
                document.createElement("tr");


            let actionHTML = `
                <span class="no-action">—</span>
            `;


            const status =
                String(device.status || "")
                    .toLowerCase();


            // =================================================
            // UNKNOWN DEVICE
            // =================================================

            if (status === "unknown") {

                actionHTML = `
                    <button
                        class="approve-btn"
                        onclick="approveDevice('${device.ip}')"
                    >
                        ✓ Approve
                    </button>
                `;

            }


            // =================================================
            // KNOWN DEVICE
            // =================================================

            else if (status === "known") {

                actionHTML = `
                    <span class="approved-status">
                        ✓ Approved
                    </span>
                `;

            }


            // =================================================
            // DEVICE ROW
            // =================================================

            row.innerHTML = `
                <td>
                    ${device.id ?? "-"}
                </td>

                <td>
                    ${device.ip ?? "-"}
                </td>

                <td>
                    ${device.mac ?? "-"}
                </td>

                <td>
                    ${device.hostname ?? "-"}
                </td>

                <td>
                    <span
                        class="status-badge ${getStatusClass(device.status)}"
                    >
                        ${device.status ?? "-"}
                    </span>
                </td>

                <td>
                    ${device.last_seen ?? "-"}
                </td>

                <td class="action-cell">
                    ${actionHTML}
                </td>
            `;


            tableBody.appendChild(row);

        });


    } catch (error) {

        console.error(
            "Dashboard error:",
            error
        );


        const tableBody =
            document.getElementById(
                "devices-table-body"
            );


        if (tableBody) {

            tableBody.innerHTML = `
                <tr>
                    <td
                        colspan="7"
                        class="error-table"
                    >
                        ⚠️ Cannot connect to server
                    </td>
                </tr>
            `;

        }

    }

}


// =====================================================
// STATUS BADGE
// =====================================================

function getStatusClass(status) {

    if (!status) {

        return "status-unknown";

    }


    switch (
        String(status).toLowerCase()
    ) {

        case "online":

            return "status-online";


        case "offline":

            return "status-offline";


        case "known":

            return "status-known";


        case "unknown":

            return "status-unknown";


        default:

            return "status-unknown";

    }

}


// =====================================================
// APPROVE UNKNOWN DEVICE
// =====================================================

async function approveDevice(ip) {

    try {

        console.log(
            "Approving device:",
            ip
        );


        const response =
            await fetch(
                `${API_URL}/api/devices/${encodeURIComponent(ip)}/approve`,
                {
                    method: "POST"
                }
            );


        const data =
            await response.json();


        console.log(
            "Approve response:",
            data
        );


        if (!response.ok || !data.success) {

            throw new Error(
                data.message ||
                "Approval failed"
            );

        }


        alert(
            "Device approved successfully."
        );


        // Reload dashboard
        await loadDashboard();


        // Reload security alerts
        await loadSecurityAlerts();


    } catch (error) {

        console.error(
            "Approve device error:",
            error
        );


        alert(
            error.message ||
            "Failed to approve device."
        );

    }

}


// =====================================================
// LOAD SECURITY ALERTS
// =====================================================

async function loadSecurityAlerts() {

    const alertContainer =
        document.getElementById(
            "security-alerts"
        );


    if (!alertContainer) {

        console.error(
            "Security alerts container not found."
        );

        return;

    }


    try {

        const response =
            await fetch(
                `${API_URL}/api/security-alerts`
            );


        if (!response.ok) {

            throw new Error(
                "Security server error: " +
                response.status
            );

        }


        const data =
            await response.json();


        console.log(
            "Security alerts API response:",
            data
        );


        const alerts =
            data.alerts || [];


        // =================================================
        // ALERT COUNT
        // =================================================

        const alertCount =
            document.getElementById(
                "alert-count"
            );


        if (alertCount) {

            alertCount.textContent =
                `${alerts.length} Alerts`;

        }


        // =================================================
        // NO ALERTS
        // =================================================

        if (alerts.length === 0) {

            alertContainer.innerHTML =
                "<p>No security alerts.</p>";

            return;

        }


        // =================================================
        // CLEAR OLD ALERTS
        // =================================================

        alertContainer.innerHTML = "";


        // =================================================
        // DISPLAY ALERTS
        // =================================================

        alerts.forEach(alert => {

            const alertCard =
                document.createElement("div");


            // -------------------------------------------------
            // ALERT TYPE
            // -------------------------------------------------

            const alertType =
                String(
                    alert.alert_type ||
                    "security-alert"
                )
                .toLowerCase()
                .replace(/\s+/g, "-");


            // -------------------------------------------------
            // ALERT ICON
            // -------------------------------------------------

            let icon = "⚠️";


            if (
                alertType.includes("offline")
            ) {

                icon = "🔴";

            }

            else if (
                alertType.includes("unknown")
            ) {

                icon = "🚨";

            }

            else if (
                alertType.includes("new")
            ) {

                icon = "⚠️";

            }

            else if (
                alertType.includes("ip")
            ) {

                icon = "🔵";

            }


            // -------------------------------------------------
            // APPROVE BUTTON
            // -------------------------------------------------

            let approveButton = "";


            if (
                alert.ip &&
                (
                    alertType.includes("unknown") ||
                    alertType.includes("new")
                )
            ) {

                approveButton = `
                    <button
                        class="alert-approve-btn"
                        onclick="approveDevice('${alert.ip}')"
                    >
                        ✓ Approve Device
                    </button>
                `;

            }


            // -------------------------------------------------
            // ALERT CARD
            // -------------------------------------------------

            alertCard.className =
                `alert-card ${alertType}`;


            alertCard.innerHTML = `

                <div class="alert-header">

                    <div class="alert-title">

                        <span class="alert-icon">
                            ${icon}
                        </span>

                        <span>
                            ${formatAlertTitle(
                                alert.alert_type
                            )}
                        </span>

                    </div>


                    <div class="alert-time">

                        ${alert.created_at || "-"}

                    </div>

                </div>


                <div class="alert-message">

                    ${alert.message ||
                        "Security event detected."}

                </div>


                ${
                    alert.ip
                    ? `
                        <div class="alert-ip">

                            <span>
                                IP Address:
                            </span>

                            ${alert.ip}

                        </div>
                    `
                    : ""
                }


                ${approveButton}

            `;


            alertContainer.appendChild(
                alertCard
            );

        });


    } catch (error) {

        console.error(
            "Security alerts error:",
            error
        );


        alertContainer.innerHTML = `

            <div class="security-error">

                <div>
                    🔴
                </div>

                <div>

                    <strong>
                        Unable to load security alerts
                    </strong>

                    <small>
                        Please make sure the Flask server is running.
                    </small>

                </div>

            </div>

        `;

    }

}


// =====================================================
// FORMAT ALERT TITLE
// =====================================================

function formatAlertTitle(type) {

    if (!type) {

        return "Security Alert";

    }


    return String(type)
        .replace(/[-_]/g, " ")
        .replace(
            /\b\w/g,
            letter => letter.toUpperCase()
        );

}


// =====================================================
// LOAD LOGIN HISTORY
// =====================================================

async function loadLoginHistory() {

    try {

        const response =
            await fetch(
                `${API_URL}/api/login-history`
            );


        if (!response.ok) {

            throw new Error(
                "Login history server error: " +
                response.status
            );

        }


        const data =
            await response.json();


        console.log(
            "Login history API response:",
            data
        );


        const tableBody =
            document.getElementById(
                "login-history-body"
            );


        const loginCount =
            document.getElementById(
                "login-count"
            );


        if (!tableBody) {

            console.error(
                "Login history table not found."
            );

            return;

        }


        if (!data.success) {

            tableBody.innerHTML = `
                <tr>
                    <td colspan="4">
                        Unable to load login history.
                    </td>
                </tr>
            `;

            return;

        }


        const history =
            data.login_history || [];


        if (loginCount) {

            loginCount.textContent =
                `${history.length} Logins`;

        }


        // =================================================
        // NO LOGIN HISTORY
        // =================================================

        if (history.length === 0) {

            tableBody.innerHTML = `
                <tr>
                    <td colspan="4">
                        No login activity found.
                    </td>
                </tr>
            `;

            return;

        }


        // =================================================
        // DISPLAY LOGIN HISTORY
        // =================================================

        tableBody.innerHTML =
            history.map(login => `

                <tr>

                    <td>
                        ${login.id ?? "-"}
                    </td>

                    <td>
                        ${login.email ?? "-"}
                    </td>

                    <td>
                        ${login.login_time ?? "-"}
                    </td>

                    <td>
                        ${login.ip_address || "Unknown"}
                    </td>

                </tr>

            `).join("");


    } catch (error) {

        console.error(
            "Login history error:",
            error
        );

    }

}


// =====================================================
// REFRESH BUTTON
// =====================================================

const refreshButton =
    document.getElementById(
        "refresh-btn"
    );


if (refreshButton) {

    refreshButton.addEventListener(
        "click",
        async () => {

            refreshButton.disabled = true;


            refreshButton.textContent =
                "⟳ Refreshing...";


            try {

                await loadDashboard();

                await loadSecurityAlerts();

                await loadLoginHistory();

            } finally {

                refreshButton.disabled = false;

                refreshButton.textContent =
                    "🔄 Refresh";

            }

        }
    );

}


// =====================================================
// INITIAL LOAD
// =====================================================

document.addEventListener(
    "DOMContentLoaded",
    () => {

        loadDashboard();

        loadSecurityAlerts();

        loadLoginHistory();

    }
);


// =====================================================
// AUTOMATIC REFRESH
// =====================================================

setInterval(
    () => {

        loadDashboard();

        loadSecurityAlerts();

    },
    5000
);


// =====================================================
// LOGOUT
// =====================================================

function logout() {

    console.log(
        "Logging out..."
    );


    sessionStorage.removeItem(
        "isLoggedIn"
    );


    window.location.href =
        "./index.html";

}

// =====================================================
// EXPORT SECURITY REPORT
// =====================================================

const exportReportButton = document.getElementById("export-report-btn");

if (exportReportButton) {
    exportReportButton.addEventListener("click", async () => {
        try {
            exportReportButton.disabled = true;
            exportReportButton.textContent = "⏳ Generating Report...";

            const response = await fetch("/api/export-report");

            if (!response.ok) {
                throw new Error("Could not export the security report.");
            }

            const blob = await response.blob();
            const url = URL.createObjectURL(blob);

            const link = document.createElement("a");
            link.href = url;
            link.download = "IP_Address_Finder_Security_Report.pdf";

            document.body.appendChild(link);
            link.click();
            link.remove();

            URL.revokeObjectURL(url);

        } catch (error) {
            console.error("Report export error:", error);
            alert(error.message || "Failed to export report.");

        } finally {
            exportReportButton.disabled = false;
            exportReportButton.textContent = "📄 Export Security Report";
        }
    });
}