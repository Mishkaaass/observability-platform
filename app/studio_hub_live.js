/* Two independent read-only refresh loops; no returned code executes. */
(() => {
    "use strict";
    const feedback = document.getElementById("live-feedback");
    if (!feedback) return;
    const profiles = {healthy: "Normal", mixed: "Mixed", incident: "Incident"};
    const states = {
        idle: "Not started", running: "Sending real orders",
        stopping: "Stopping after the current request", stopped: "Stopped",
        finished: "Session complete", failed: "Stopped unexpectedly"
    };
    let busy = false;
    let sequence = 0;
    let controlFailed = false;

    function showTraffic(data) {
        const put = (key, value) => {
            const element = document.querySelector('[data-traffic="' + key + '"]');
            if (element) element.textContent = String(value);
        };
        for (const key of ["responses", "success", "server_errors", "transport_errors"]) {
            put(key, data[key]);
        }
        put("ratio", data.responses ? (100 * data.success / data.responses).toFixed(1) + "%" : "No data");
        put("profile", profiles[data.profile] || "None");
        const seconds = data.remaining_seconds;
        put("remaining", Math.floor(seconds / 60) + ":" + String(seconds % 60).padStart(2, "0"));
        put("last", data.last_status === null ? "No response yet"
            : "Last response: HTTP " + data.last_status + " · " + data.last_duration_ms + " ms");
        put("error", data.error || "");
        const state = document.getElementById("traffic-state");
        if (state) {
            state.textContent = data.pending_profile ? "Switching to " + profiles[data.pending_profile]
                : states[data.state] || "Unknown";
            state.className = "pill " + (data.state === "failed" ? "danger"
                : data.state === "running" && !data.pending_profile ? "good" : "neutral");
        }
        const header = document.getElementById("traffic-header");
        if (header) header.textContent = "Traffic: " + (data.pending_profile ? "Switching"
            : data.state.charAt(0).toUpperCase() + data.state.slice(1));
        for (const button of document.querySelectorAll(".traffic-form button")) {
            const selected = data.state === "running" && data.profile === button.value;
            if (button.value !== "stop") button.setAttribute("aria-pressed", String(selected));
            button.disabled = busy || (button.value === "stop"
                ? !["running", "stopping"].includes(data.state)
                : selected || Boolean(data.pending_profile) || data.state === "stopping");
        }
    }

    function controlMessage(message) {
        const element = document.getElementById("traffic-feedback");
        if (element) element.textContent = message;
    }

    async function trafficPoll() {
        if (!document.hidden && !busy) {
            const ticket = sequence;
            try {
                const response = await fetch("/api/hub/traffic", {
                    cache: "no-store", credentials: "same-origin",
                    redirect: "error", signal: AbortSignal.timeout(2500)
                });
                if (!response.ok) throw Error("status");
                const data = await response.json();
                if (ticket === sequence && !busy) {
                    showTraffic(data);
                    controlMessage(controlFailed ? "Control not confirmed; current session shown. Retry or refresh." : "");
                }
            } catch {
                if (ticket === sequence && !busy) controlMessage("Session refresh unavailable · previous values shown");
            }
        }
        window.setTimeout(trafficPoll, 1000);
    }

    document.addEventListener("submit", async event => {
        const form = event.target;
        if (!form.matches(".traffic-form") || !event.submitter) return;
        event.preventDefault();
        if (busy) return;
        busy = true;
        controlFailed = false;
        sequence++;
        const body = new URLSearchParams(new FormData(form));
        body.set("mode", event.submitter.value);
        for (const button of form.querySelectorAll("button")) button.disabled = true;
        controlMessage("Applying scenario change…");
        try {
            const response = await fetch("/hub/traffic", {
                method: "POST", body, credentials: "same-origin", redirect: "error",
                headers: {"Accept": "application/json"}, signal: AbortSignal.timeout(5000)
            });
            if (!response.ok) throw Error("status");
            const data = await response.json();
            busy = false;
            showTraffic(data);
            controlMessage("");
        } catch {
            busy = false;
            controlFailed = true;
            controlMessage("Control request not confirmed. Refresh session before retrying.");
        }
    });

    function replaceSection(current, incoming) {
        if (!current || !incoming || current.contains(document.activeElement)) return;
        const selection = window.getSelection();
        if (selection && !selection.isCollapsed) return;
        const open = Array.from(current.querySelectorAll("details")).map(element => element.open);
        const replacement = document.importNode(incoming, true);
        replacement.querySelectorAll("details").forEach((element, index) => {
            if (index < open.length) element.open = open[index];
        });
        current.replaceWith(replacement);
    }

    async function refresh() {
        if (document.hidden) {
            window.setTimeout(refresh, 5000);
            return;
        }
        try {
            const response = await fetch(window.location.href, {
                cache: "no-store", credentials: "same-origin",
                redirect: "error", signal: AbortSignal.timeout(10000)
            });
            if (![200, 503].includes(response.status)) throw Error("status");
            const next = new DOMParser().parseFromString(await response.text(), "text/html");
            const oldContent = document.getElementById("live-content");
            const newContent = next.getElementById("live-content");
            if (!newContent || !oldContent) throw Error("view");
            // Never replace focused traffic controls or overwrite faster session data.
            if (oldContent.querySelector(".traffic-control")) {
                const oldToken = oldContent.querySelector(".traffic-form input[name=token]");
                const newToken = newContent.querySelector(".traffic-form input[name=token]");
                if (!busy && oldToken && newToken) oldToken.value = newToken.value;
                const selector = ".overview-state, :scope > .panel:not(.traffic-control)";
                const sections = oldContent.querySelectorAll(selector);
                const incoming = newContent.querySelectorAll(selector);
                if (sections.length === incoming.length) {
                    sections.forEach((section, index) => replaceSection(section, incoming[index]));
                }
            } else {
                replaceSection(oldContent, newContent);
            }
            const header = document.getElementById("live-header");
            const incomingHeader = next.getElementById("live-header");
            if (header && incomingHeader) {
                for (const selector of [".pill", "time"]) {
                    const old = header.querySelector(selector);
                    const fresh = incomingHeader.querySelector(selector);
                    if (old && fresh) old.replaceWith(document.importNode(fresh, true));
                }
            }
            const content = document.getElementById("live-content");
            const focused = document.activeElement;
            feedback.textContent = response.status === 503 ? "Live · partial evidence"
                : content && content.contains(focused) && !focused.closest(".traffic-control")
                    ? "Live · some updates resume after interaction"
                    : "Live · session 1 s / telemetry 5 s";
        } catch {
            feedback.textContent = "Telemetry refresh failed · previous data shown";
        } finally {
            window.setTimeout(refresh, 5000);
        }
    }
    trafficPoll();
    window.setTimeout(refresh, 5000);
})();
