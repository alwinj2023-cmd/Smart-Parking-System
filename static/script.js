"use strict";

/* Identify whether the current user is staff */
const isStaff = document.body.dataset.staff === "true";

const parkingGrid = document.getElementById("parking-grid");

let parkingSlots = [];
let isUpdating = false;


/* Safely read a response, including non-JSON error responses */
async function readResponse(response) {
    const text = await response.text();

    if (!text) {
        return {};
    }

    try {
        return JSON.parse(text);
    } catch {
        throw new Error(
            `Server returned an invalid response (HTTP ${response.status}).`
        );
    }
}


/* Load parking slots from Flask and SQLite */
async function loadParkingSlots() {
    const response = await fetch("/api/slots", {
        cache: "no-store"
    });

    const data = await readResponse(response);

    if (!response.ok) {
        throw new Error(
            data.error ||
            `Could not load parking slots (HTTP ${response.status}).`
        );
    }

    if (!Array.isArray(data)) {
        throw new Error("The parking slots response is not a list.");
    }

    parkingSlots = data;
    window.latestParkingSlots = data;

    const lastUpdated = document.getElementById("last-updated");
    if (lastUpdated) {
        lastUpdated.textContent =
            `Last synced: ${new Date().toLocaleTimeString()}`;
        lastUpdated.classList.remove("sync-error");
    }

    renderDashboard();
}


/* Render dashboard statistics and parking grid */
function renderDashboard() {
    if (!parkingGrid) return;

    const occupied = parkingSlots.filter(
        slot => slot.status === "occupied"
    ).length;

    const total = parkingSlots.length;
    const available = total - occupied;

    const occupancyRate = total > 0
        ? Math.round((occupied / total) * 100)
        : 0;

    const availabilityRate = total > 0
        ? Math.round((available / total) * 100)
        : 0;


    /* Main parking statistics */
    document.getElementById("total-count").textContent = total;

    document.getElementById("available-count").textContent =
        available;

    document.getElementById("occupied-count").textContent =
        occupied;

    document.getElementById("occupancy").textContent =
        `${occupancyRate}% occupied`;


    /* Occupancy analytics */
    document.getElementById("occupancy-rate").textContent =
        `${occupancyRate}%`;

    document.getElementById("occupancy-bar").style.width =
        `${occupancyRate}%`;

    document.getElementById("occupancy-progress").setAttribute(
        "aria-valuenow",
        occupancyRate
    );

    document.getElementById("occupied-summary").textContent =
        `${occupied} of ${total} slots occupied`;


    /* Availability analytics */
    document.getElementById("availability-rate").textContent =
        `${availabilityRate}%`;

    document.getElementById("availability-bar").style.width =
        `${availabilityRate}%`;

    document.getElementById("availability-progress").setAttribute(
        "aria-valuenow",
        availabilityRate
    );

    document.getElementById("available-summary").textContent =
        `${available} of ${total} slots available`;

    /* Customer open-slots summary strip */
    const availableSlotsList = document.getElementById("available-slots-list");
    if (availableSlotsList) {
        availableSlotsList.replaceChildren();

        const openSlots = parkingSlots.filter(
            slot => slot.status !== "occupied"
        );

        if (openSlots.length === 0) {
            const emptyMsg = document.createElement("span");
            emptyMsg.className = "slot-pill-empty";
            emptyMsg.textContent = "All slots are currently occupied.";
            availableSlotsList.appendChild(emptyMsg);
        } else {
            openSlots.forEach(slotData => {
                const pill = document.createElement("span");
                pill.className = "slot-pill";
                pill.textContent =
                    `Slot ${String(Number(slotData.slot_id)).padStart(2, "0")}`;
                availableSlotsList.appendChild(pill);
            });
        }
    }

    /* Rebuild the parking grid */
    parkingGrid.replaceChildren();

    if (!isStaff) {
        parkingGrid.setAttribute("role", "list");
    } else {
        parkingGrid.removeAttribute("role");
    }

    parkingSlots.forEach(slotData => {
        const slotId = Number(slotData.slot_id);

        const isOccupied = slotData.status === "occupied";

        const slot = document.createElement(isStaff ? "button" : "div");

        if (isStaff) {
            slot.type = "button";
            slot.disabled = isUpdating;
        } else {
            slot.setAttribute("role", "listitem");
        }

        slot.className =
            `slot ${isOccupied ? "occupied" : "available"}${isStaff ? "" : " readonly"}`;

        const carIcon = document.createElement("span");

        carIcon.className = "car-icon";

        carIcon.textContent = isOccupied ? "🚗" : "🅿️";

        const slotName = document.createElement("strong");

        slotName.textContent =
            `Slot ${String(slotId).padStart(2, "0")}`;

        const slotStatus = document.createElement("small");

        slotStatus.textContent =
            isOccupied ? "Occupied" : "Available";

        slot.append(carIcon, slotName, slotStatus);

        slot.setAttribute(
            "aria-label",
            `Slot ${slotId}, ${isOccupied ? "occupied" : "available"}`
        );

        /* Only staff can change slot status */
        if (isStaff) {
            slot.addEventListener("click", () => {
                updateSlotStatus(slotId, isOccupied);
            });
        }

        parkingGrid.appendChild(slot);
    });
}


/* Save parking status changes in Flask and SQLite */
async function updateSlotStatus(slotId, isOccupied) {

    /* Extra protection: customers cannot update slots */
    if (!isStaff || isUpdating) return;

    isUpdating = true;

    renderDashboard();

    const newStatus = isOccupied
        ? "available"
        : "occupied";

    try {
        const response = await fetch(`/api/slots/${slotId}`, {
            method: "POST",
            cache: "no-store",

            headers: {
                "Content-Type": "application/json",
                "Accept": "application/json"
            },

            body: JSON.stringify({
                status: newStatus
            })
        });

        const result = await readResponse(response);

        if (!response.ok) {
            throw new Error(
                result.error ||
                `Parking update failed (HTTP ${response.status}).`
            );
        }

        /* Reload saved parking information */
        await loadParkingSlots();

        await loadSessionAnalytics();

    } catch (error) {
        console.error("Parking update failed:", error);

        alert(
            "Could not save the parking status.\n\n" +
            error.message +
            "\n\nCheck the Flask terminal for details."
        );

        /* Reload the latest saved state */
        try {
            await loadParkingSlots();
        } catch (reloadError) {
            console.error(
                "Could not reload parking slots:",
                reloadError
            );
        }

        await loadSessionAnalytics();

    } finally {
        isUpdating = false;

        renderDashboard();
    }
}


/* Load parking session analytics for staff only */
async function loadSessionAnalytics() {

    if (!isStaff) return;

    const statusElement = document.getElementById(
        "session-analytics-status"
    );

    try {
        const response = await fetch("/api/analytics", {
            cache: "no-store"
        });

        const data = await readResponse(response);

        if (!response.ok) {
            throw new Error(
                data.error ||
                `Analytics request failed (HTTP ${response.status}).`
            );
        }

        document.getElementById("total-sessions").textContent =
            data.total_sessions ?? 0;

        document.getElementById("completed-sessions").textContent =
            data.completed_sessions ?? 0;

        document.getElementById("active-sessions").textContent =
            data.active_sessions ?? 0;

        const average = Number(
            data.average_duration_minutes ?? 0
        );

        const longest = Number(
            data.longest_duration_minutes ?? 0
        );

        document.getElementById("average-duration").textContent =
            `${average.toFixed(2)} min`;

        document.getElementById("longest-duration").textContent =
            `${longest.toFixed(2)} min`;

        if (statusElement) {
            statusElement.textContent = "Live data updated";
        }

    } catch (error) {
        console.error("Session analytics failed:", error);

        if (statusElement) {
            statusElement.textContent =
                "Analytics temporarily unavailable";
        }
    }
}


/* Display the current date and time */
function updateClock() {
    const clock = document.getElementById("current-time");

    if (clock) {
        clock.textContent = new Date().toLocaleString();
    }
}


/* Initialize the dashboard */
async function initializeDashboard() {

    try {
        await loadParkingSlots();

    } catch (error) {
        console.error("Dashboard loading failed:", error);

        if (parkingGrid) {
            parkingGrid.textContent =
                "Unable to load parking slots. Check the Flask server.";
        }

        const lastUpdated = document.getElementById("last-updated");
        if (lastUpdated) {
            lastUpdated.textContent = "Connection unavailable";
            lastUpdated.classList.add("sync-error");
        }
    }

    /* Only staff receive session analytics */
    if (isStaff) {
        await loadSessionAnalytics();
    }
}


/* Start the dashboard */
initializeDashboard();

updateClock();

setInterval(updateClock, 1000);


/* Refresh parking availability every 5 seconds */
setInterval(async () => {
    if (!isUpdating) {
        try {
            await loadParkingSlots();
        } catch (error) {
            console.error("Parking refresh failed:", error);

            const lastUpdated = document.getElementById("last-updated");
            if (lastUpdated) {
                lastUpdated.textContent = "Reconnecting to live feed...";
                lastUpdated.classList.add("sync-error");
            }
        }
    }
}, 5000);


/* Refresh session analytics every 5 seconds for staff */
if (isStaff) {
    setInterval(loadSessionAnalytics, 5000);
}