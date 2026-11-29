/* Refresh only the trusted workspace view; never execute returned code. */
(() => {
    "use strict";
    const feedback = document.getElementById("live-feedback");
    if (!feedback) return;

    function updateSection(next, id) {
        const current = document.getElementById(id);
        const incoming = next.getElementById(id);
        if (!current || !incoming) return;
        if (current.contains(document.activeElement)) return;
        const selection = window.getSelection();
        if (selection && !selection.isCollapsed) return;

        const open = Array.from(current.querySelectorAll("details")).map(
            element => element.open
        );
        const duration = current.querySelector("select[name=seconds]");
        const selected = duration ? duration.value : null;
        const replacement = document.importNode(incoming, true);
        replacement.querySelectorAll("details").forEach((element, index) => {
            if (index < open.length) element.open = open[index];
        });
        const nextDuration = replacement.querySelector("select[name=seconds]");
        if (nextDuration && selected !== null) nextDuration.value = selected;
        current.replaceWith(replacement);
    }

    async function refresh() {
        if (document.hidden) {
            window.setTimeout(refresh, 5000);
            return;
        }
        try {
            const response = await fetch(window.location.href, {
                cache: "no-store",
                credentials: "same-origin",
                redirect: "error",
                signal: AbortSignal.timeout(10000)
            });
            if (![200, 503].includes(response.status)) throw Error("status");
            const next = new DOMParser().parseFromString(
                await response.text(), "text/html"
            );
            if (!next.getElementById("live-content")) throw Error("view");
            updateSection(next, "live-header");
            updateSection(next, "traffic-readout");
            updateSection(next, "live-content");
            // Controls remain usable even when a focused select pauses chart updates.
            for (const button of document.querySelectorAll(".traffic-form button")) {
                const incoming = Array.from(
                    next.querySelectorAll(".traffic-form button")
                ).find(item => item.value === button.value);
                if (incoming) button.disabled = incoming.disabled;
            }
            const token = document.querySelector(".traffic-form input[name=token]");
            const incomingToken = next.querySelector(".traffic-form input[name=token]");
            if (token && incomingToken) token.value = incomingToken.value;
            const content = document.getElementById("live-content");
            if (content && content.contains(document.activeElement)) {
                feedback.textContent = "Live · updates resume after interaction";
            } else {
                feedback.textContent = response.status === 503
                    ? "Live · partial evidence"
                    : "Live · 5 s";
            }
        } catch {
            feedback.textContent = "Refresh failed · previous data shown";
        } finally {
            window.setTimeout(refresh, 5000);
        }
    }
    window.setTimeout(refresh, 5000);
})();
