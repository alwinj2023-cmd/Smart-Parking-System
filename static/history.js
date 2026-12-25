
const historyBody = document.getElementById("history-table-body");
const filterControl = document.getElementById("history-filter");

let events = [];
let slots = [];

async function loadHistoryPage() {
    const message = document.getElementById("history-message");
    message.textContent = "Loading parking records...";

    try {
        const [eventsResponse, slotsResponse] = await Promise.all([
            fetch("/api/events", { cache: "no-store" }),
            fetch("/api/slots", { cache: "no-store" })
        ]);

        if (!eventsResponse.ok || !slotsResponse.ok) {
            throw new Error("The server could not load parking data.");
        }

        events = await eventsResponse.json();
        slots = await slotsResponse.json();

        renderHistory();
        renderCurrentSlots();

        message.textContent = `Showing ${events.length} recent recorded event(s).`;
    } catch (error) {
        console.error("Could not load parking history:", error);
        message.textContent =
            "Unable to load records. Check that the Flask server is running.";
        historyBody.replaceChildren();

        const row = historyBody.insertRow();
        const cell = row.insertCell();
        cell.colSpan = 5;
        cell.textContent = "Failed to load parking history.";
    }
}

function renderHistory() {
    const filter = filterControl.value;

    const filteredEvents = events.filter(event =>
        filter === "ALL" || event.event_type === filter
    );

    document.getElementById("event-count").textContent = events.length;
    document.getElementById("entry-count").textContent =
        events.filter(event => event.event_type === "ENTRY").length;
    document.getElementById("exit-count").textContent =
        events.filter(event => event.event_type === "EXIT").length;

    historyBody.replaceChildren();

    if (filteredEvents.length === 0) {
        const row = historyBody.insertRow();
        const cell = row.insertCell();
        cell.colSpan = 5;
        cell.textContent = "No events match this filter yet.";
        return;
    }

    const statusBySlot = new Map(
        slots.map(slot => [slot.slot_id, slot.status])
    );

    filteredEvents.forEach(event => {
        const row = historyBody.insertRow();

        const values = [
            event.event_id,
            `Slot ${String(event.slot_id).padStart(2, "0")}`,
            event.event_type,
            (statusBySlot.get(event.slot_id) || "unknown").toUpperCase(),
            formatDate(event.event_time)
        ];

        values.forEach((value, index) => {
            const cell = row.insertCell();
            cell.textContent = value;

            if (index === 2) {
                cell.className = event.event_type === "ENTRY"
                    ? "event-entry"
                    : "event-exit";
            }

            if (index === 3) {
                const status = statusBySlot.get(event.slot_id);
                if (status) {
                    cell.className = status === "occupied"
                        ? "status-occupied"
                        : "status-available";
                }
            }
        });
    });
}

function renderCurrentSlots() {
    const container = document.getElementById("history-slots");
    container.replaceChildren();

    const occupied = slots.filter(slot => slot.status === "occupied").length;
    document.getElementById("slot-summary").textContent =
        `${slots.length - occupied} available · ${occupied} occupied`;

    slots.forEach(slotData => {
        const occupiedNow = slotData.status === "occupied";
        const card = document.createElement("div");
        card.className = `slot ${occupiedNow ? "occupied" : "available"}`;

        const icon = document.createElement("span");
        icon.className = "car-icon";
        icon.textContent = occupiedNow ? "🚗" : "🅿️";

        const name = document.createElement("strong");
        name.textContent = `Slot ${String(slotData.slot_id).padStart(2, "0")}`;

        const status = document.createElement("small");
        status.textContent = occupiedNow ? "Occupied" : "Available";

        card.append(icon, name, status);
        container.appendChild(card);
    });
}

function formatDate(value) {
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

filterControl.addEventListener("change", renderHistory);
document.getElementById("refresh-history").addEventListener(
    "click", loadHistoryPage
);

loadHistoryPage();
