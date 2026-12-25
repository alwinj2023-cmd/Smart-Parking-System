
let dailyChart = null;
let peakChart = null;

async function loadParkingCharts() {
    const status = document.getElementById("chart-status");

    try {
        const responses = await Promise.all([
            fetch("/api/analytics/daily", { cache: "no-store" }),
            fetch("/api/analytics/peak-hours", { cache: "no-store" })
        ]);

        if (!responses[0].ok || !responses[1].ok) {
            throw new Error("Unable to fetch parking analytics. Please check staff login.");
        }

        if (typeof Chart === "undefined") {
            throw new Error("Chart.js did not load. Check your internet connection.");
        }

        const daily = await responses[0].json();
        const peak = await responses[1].json();

        if (
            !daily ||
            !Array.isArray(daily.labels) ||
            !Array.isArray(daily.entries) ||
            !Array.isArray(daily.exits) ||
            !peak ||
            !Array.isArray(peak.labels) ||
            !Array.isArray(peak.entries)
        ) {
            throw new Error("Analytics data format is invalid.");
        }

        const dailyCanvas = document.getElementById("daily-chart");
        const peakCanvas = document.getElementById("peak-chart");

        if (!dailyCanvas || !peakCanvas) {
            throw new Error("Chart canvas elements are missing from index.html.");
        }

        const dailyLabels = daily.labels.map(date => {
            const parts = date.split("-");
            return parts.length === 3
                ? `${parts[2]}/${parts[1]}`
                : date;
        });

        // Destroy old charts only after the new data is available.
        if (dailyChart) {
            dailyChart.destroy();
            dailyChart = null;
        }

        if (peakChart) {
            peakChart.destroy();
            peakChart = null;
        }

        // Daily Entries vs Exits Chart
        dailyChart = new Chart(dailyCanvas, {
            type: "bar",
            data: {
                labels: dailyLabels,
                datasets: [
                    {
                        label: "Entries",
                        data: daily.entries,
                        backgroundColor: "#22c55e",
                        borderRadius: 5
                    },
                    {
                        label: "Exits",
                        data: daily.exits,
                        backgroundColor: "#f87171",
                        borderRadius: 5
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: {
                            precision: 0
                        }
                    }
                }
            }
        });

        // Peak Parking Hours Chart
        peakChart = new Chart(peakCanvas, {
            type: "line",
            data: {
                labels: peak.labels,
                datasets: [
                    {
                        label: "Vehicle Entries",
                        data: peak.entries,
                        borderColor: "#60a5fa",
                        backgroundColor: "rgba(96, 165, 250, 0.18)",
                        fill: true,
                        tension: 0.3,
                        pointRadius: 3
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: {
                            precision: 0
                        }
                    },
                    x: {
                        ticks: {
                            maxTicksLimit: 8
                        }
                    }
                }
            }
        });

        if (status) {
            status.textContent = "Charts loaded successfully";
        }

    } catch (error) {
        console.error("Parking analytics error:", error);

        if (status) {
            status.textContent = "Charts unavailable: " + error.message;
        }
    }
}

document.addEventListener("DOMContentLoaded", loadParkingCharts);
