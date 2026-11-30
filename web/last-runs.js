// Dashboard "Last Run": this user's saved runs from GET /api/runs (newest first).
// Clicking a run opens its Simulation Report. "Clear all" sends DELETE /api/runs.

const SELECTION_KEY = "bakery.comparisonSelection"; // Compare page picks

async function requestJson(url, options) {
    const response = await fetch(url, Object.assign({ cache: "no-store" }, options));
    if (response.status === 401) {
        window.location.href = "login.html";
        throw new Error("Not logged in.");
    }
    const data = await response.json().catch(function () { return null; });
    if (!response.ok) {
        throw new Error(data && data.error ? data.error.message : "Something went wrong.");
    }
    return data;
}

async function loadLastRuns() {
    const runs = await requestJson("/api/runs");
    return Array.isArray(runs) ? runs : [];
}

function renderLastRuns(runs) {
    const content = document.getElementById("lastRunContent");
    const clearButton = document.getElementById("clearRuns");
    content.replaceChildren();
    clearButton.hidden = !runs.length;

    if (!runs.length) {
        const message = document.createElement("p");
        message.className = "lastRunMessage";
        message.textContent = "No simulation results available yet.";
        content.appendChild(message);
        return;
    }

    const list = document.createElement("ul");
    list.className = "lastRunList";

    runs
        .slice()
        .sort(function (a, b) {
            return String(b.ranAt).localeCompare(String(a.ranAt));
        })
        .slice(0, 5)
        .forEach(function (run) {
            const item = document.createElement("li");
            item.className = "lastRunItem";

            const link = document.createElement("a");
            link.className = "lastRunName";
            link.href = "SimReport.html?run=" + encodeURIComponent(run.name);
            link.textContent = run.name;

            const details = document.createElement("p");
            details.className = "lastRunDescription";
            details.textContent = [run.description, run.orderName, run.configName, run.ranAt]
                .filter(Boolean).join(" · ");

            item.append(link, details);
            list.appendChild(item);
        });

    content.appendChild(list);
}

async function initializeLastRuns() {
    const content = document.getElementById("lastRunContent");
    try {
        const runs = await loadLastRuns();
        renderLastRuns(runs);
    } catch (error) {
        content.replaceChildren();
        const message = document.createElement("p");
        message.className = "lastRunMessage";
        message.setAttribute("role", "alert");
        message.textContent = "Could not load simulation results. Please try again.";
        content.appendChild(message);
    }
}

document.getElementById("clearRuns").addEventListener("click", async function () {
    if (!window.confirm("Delete all saved simulations? This cannot be undone.")) return;
    const button = this;
    button.disabled = true;
    try {
        await requestJson("/api/runs", { method: "DELETE" });
        try { localStorage.removeItem(SELECTION_KEY); } catch (e) { /* nothing saved */ }
        renderLastRuns([]);
    } catch (error) {
        window.alert("Could not clear saved simulations: " + error.message);
    } finally {
        button.disabled = false;
    }
});

initializeLastRuns();
