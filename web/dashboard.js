// Dashboard: lists the most recent saved runs from GET /api/runs.
// Clicking a run opens its Simulation Report. "Clear all" sends DELETE /api/runs.

const LAST_RUNS_SHOWN = 5;
const SELECTION_KEY = "bakery.comparisonSelection"; // Compare page picks

const runsList = document.getElementById("lastRunsList");
const runsMessage = document.getElementById("lastRunsMessage");
const clearButton = document.getElementById("clearRuns");

function showRunsMessage(text) {
    runsMessage.textContent = text;
    runsMessage.hidden = false;
    runsList.hidden = true;
    clearButton.hidden = true;
}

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

function showRuns(runs) {
    if (runs.length === 0) {
        showRunsMessage("No simulation results available yet.");
        return;
    }

    runsList.innerHTML = "";
    runs.slice(0, LAST_RUNS_SHOWN).forEach(function (run) {
        const item = document.createElement("li");
        const link = document.createElement("a");
        link.className = "lastRunLink";
        link.href = "SimReport.html?run=" + encodeURIComponent(run.name);

        const name = document.createElement("span");
        name.className = "lastRunName";
        name.textContent = run.name;

        const details = document.createElement("span");
        details.className = "lastRunDetails";
        details.textContent = [run.orderName, run.configName, run.ranAt].filter(Boolean).join(" · ");

        link.append(name, details);
        item.appendChild(link);
        runsList.appendChild(item);
    });

    runsMessage.hidden = true;
    runsList.hidden = false;
    clearButton.hidden = false;
}

async function loadRuns() {
    try {
        showRuns(await requestJson("/api/runs"));
    } catch (error) {
        showRunsMessage("Could not load saved simulations: " + error.message);
    }
}

clearButton.addEventListener("click", async function () {
    if (!window.confirm("Delete all saved simulations? This cannot be undone.")) return;
    clearButton.disabled = true;
    try {
        await requestJson("/api/runs", { method: "DELETE" });
        try { localStorage.removeItem(SELECTION_KEY); } catch (e) { /* nothing saved */ }
        showRunsMessage("No simulation results available yet.");
    } catch (error) {
        showRunsMessage("Could not clear saved simulations: " + error.message);
    } finally {
        clearButton.disabled = false;
    }
});

loadRuns();
