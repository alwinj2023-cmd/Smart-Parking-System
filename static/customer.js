
"use strict";

/* =========================================
   SMART PARKING CUSTOMER FAQ CHATBOT
========================================= */

function formatSlotLabel(slotId) {
    return `Slot ${String(Number(slotId)).padStart(2, "0")}`;
}

function getLiveParkingSummary() {
    const slots = Array.isArray(window.latestParkingSlots)
        ? window.latestParkingSlots
        : [];

    if (slots.length > 0) {
        const availableLabels = [];
        const occupiedLabels = [];
        const slotsById = new Map();

        slots.forEach(slot => {
            const slotId = Number(slot.slot_id);
            const isOccupied = slot.status === "occupied";
            const label = formatSlotLabel(slotId);

            slotsById.set(slotId, isOccupied ? "occupied" : "available");

            if (isOccupied) {
                occupiedLabels.push(label);
            } else {
                availableLabels.push(label);
            }
        });

        return {
            total: slots.length,
            availableCount: availableLabels.length,
            occupiedCount: occupiedLabels.length,
            availableLabels,
            occupiedLabels,
            slotsById
        };
    }

    const availableElement = document.getElementById("available-count");
    const occupiedElement = document.getElementById("occupied-count");
    const totalElement = document.getElementById("total-count");

    return {
        total: totalElement ? Number(totalElement.textContent.trim()) || 10 : 10,
        availableCount: availableElement
            ? availableElement.textContent.trim()
            : "currently unavailable",
        occupiedCount: occupiedElement
            ? occupiedElement.textContent.trim()
            : "currently unavailable",
        availableLabels: [],
        occupiedLabels: [],
        slotsById: new Map()
    };
}

function getBotAnswer(question) {
    const message = question.toLowerCase().trim();
    const summary = getLiveParkingSummary();

    if (/^(hi|hello|hey|good morning|good afternoon|good evening)[!. ]*$/.test(message)) {
        return "Hello! Welcome to Smart Parking. Ask me about available slots, a specific slot number (e.g. Slot 03), reservations, or live updates.";
    }

    const slotMatch = message.match(/\bslot\s*#?\s*0*(\d+)\b/);
    if (slotMatch) {
        const slotId = Number(slotMatch[1]);
        if (slotId < 1 || slotId > summary.total) {
            return `Parking Area A has ${summary.total} slots (Slot 01 to ${formatSlotLabel(summary.total)}). Please ask about a slot within that range.`;
        }

        const slotStatus = summary.slotsById.get(slotId);
        if (!slotStatus) {
            return `Live status for ${formatSlotLabel(slotId)} is still loading. Please check the grid in a moment.`;
        }

        return slotStatus === "available"
            ? `${formatSlotLabel(slotId)} is currently AVAILABLE (green) in Parking Area A.`
            : `${formatSlotLabel(slotId)} is currently OCCUPIED (red) in Parking Area A.`;
    }

    const rules = [
        {
            keywords: ["available", "free", "empty", "open slot", "vacancy", "which slot"],
            reply: () => {
                if (summary.availableLabels.length > 0) {
                    return `There are currently ${summary.availableCount} of ${summary.total} slots available: ${summary.availableLabels.join(", ")}.`;
                }
                if (summary.availableCount === 0) {
                    return `All ${summary.total} parking slots are currently occupied. Availability refreshes every 5 seconds.`;
                }
                return `There are currently ${summary.availableCount} available parking slots out of ${summary.total}. Green cards on the dashboard indicate open spaces.`;
            }
        },
        {
            keywords: ["occupied", "taken", "full", "busy"],
            reply: () => {
                if (summary.occupiedLabels.length > 0) {
                    return `There are currently ${summary.occupiedCount} of ${summary.total} slots occupied (${summary.occupiedLabels.join(", ")}).`;
                }
                return `There are currently ${summary.occupiedCount} occupied parking slots out of ${summary.total}.`;
            }
        },
        {
            keywords: ["total", "how many slots", "parking spaces", "capacity", "area"],
            reply: () =>
                `Parking Area A has ${summary.total} monitored parking slots in total (Slot 01 through ${formatSlotLabel(summary.total)}).`
        },
        {
            keywords: ["find", "where", "get a slot", "color", "green", "red", "legend"],
            reply: () =>
                "Check the Parking Area A grid or the 'Open Slots Now' strip right below it. Green means available, and red means occupied."
        },
        {
            keywords: ["reserve", "reservation", "book", "booking", "hold"],
            reply: () =>
                "Online reservations are not currently supported. Parking operates first-come, first-served—check the live open slots here before arriving."
        },
        {
            keywords: ["hour", "timing", "open", "close", "24/7", "price", "rate", "fee", "cost", "pay", "charge"],
            reply: () =>
                "Operating hours and parking rates are managed on-site by facility staff. Please check posted signage or ask a parking attendant upon arrival."
        },
        {
            keywords: ["update", "refresh", "live", "real time", "sync", "often"],
            reply: () =>
                "This customer view is read-only and automatically syncs live parking availability from the server every 5 seconds."
        },
        {
            keywords: ["staff", "admin", "login", "contact", "help", "support", "attendant"],
            reply: () =>
                "For on-site assistance, please speak with parking facility staff. Staff members sign in through the Staff Login option on the main portal page."
        },
        {
            keywords: ["thank", "thanks"],
            reply: () => "You're welcome! Thank you for using Smart Parking."
        },
        {
            keywords: ["bye", "goodbye"],
            reply: () => "Thank you for visiting Smart Parking. Have a safe drive!"
        }
    ];

    const matchedRule = rules.find(rule =>
        rule.keywords.some(keyword => message.includes(keyword))
    );

    if (matchedRule) {
        return matchedRule.reply();
    }

    return "I can help with available slots, checking a specific slot (like 'Slot 03'), occupied slots, reservations, hours/rates, and live updates. What would you like to know?";
}


/* Add a message to the chat window */

function addChatMessage(message, sender) {
    const chatMessages = document.getElementById("faq-chat-messages");

    if (!chatMessages) return;

    const messageElement = document.createElement("div");

    messageElement.className =
        sender === "user"
            ? "faq-message faq-user-message"
            : "faq-message faq-bot-message";

    messageElement.textContent = message;

    chatMessages.appendChild(messageElement);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}


/* Send a customer question */

function sendChatMessage(question) {
    const cleanedQuestion = question.trim();

    if (!cleanedQuestion) return;

    addChatMessage(cleanedQuestion, "user");

    const answer = getBotAnswer(cleanedQuestion);

    addChatMessage(answer, "bot");
}


/* Initialize chatbot controls */

function initializeChatbot() {
    const toggleButton = document.getElementById("faq-chat-toggle");
    const closeButton = document.getElementById("faq-chat-close");
    const chatWindow = document.getElementById("faq-chat-window");
    const chatForm = document.getElementById("faq-chat-form");
    const chatInput = document.getElementById("faq-chat-input");

    if (
        !toggleButton ||
        !closeButton ||
        !chatWindow ||
        !chatForm ||
        !chatInput
    ) {
        console.error("Chatbot elements could not be found.");
        return;
    }

    function openChat() {
        chatWindow.classList.add("open");
        chatWindow.setAttribute("aria-hidden", "false");
        toggleButton.setAttribute("aria-expanded", "true");
        chatInput.focus();
    }

    function closeChat() {
        chatWindow.classList.remove("open");
        chatWindow.setAttribute("aria-hidden", "true");
        toggleButton.setAttribute("aria-expanded", "false");
        toggleButton.focus();
    }

    toggleButton.addEventListener("click", () => {
        if (chatWindow.classList.contains("open")) {
            closeChat();
        } else {
            openChat();
        }
    });

    closeButton.addEventListener("click", closeChat);

    document.addEventListener("keydown", event => {
        if (event.key === "Escape" && chatWindow.classList.contains("open")) {
            closeChat();
        }
    });

    chatForm.addEventListener("submit", event => {
        event.preventDefault();

        sendChatMessage(chatInput.value);

        chatInput.value = "";
        chatInput.focus();
    });

    document.querySelectorAll(".faq-quick-questions button")
        .forEach(button => {
            button.addEventListener("click", () => {
                const question = button.dataset.question;

                if (question) {
                    if (!chatWindow.classList.contains("open")) {
                        openChat();
                    }
                    sendChatMessage(question);
                }
            });
        });
}


/* Start chatbot after page loads */

document.addEventListener("DOMContentLoaded", initializeChatbot);
