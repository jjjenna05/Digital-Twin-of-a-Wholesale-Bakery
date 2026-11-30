// Replace this mock loader with the saved-runs API when it is available.
async function loadLastRuns() {
    return [];
}

function renderLastRuns(runs) {
    const content = document.getElementById("lastRunContent");
    content.replaceChildren();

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
            return new Date(b.ranAt) - new Date(a.ranAt);
        })
        .slice(0, 5)
        .forEach(function (run) {
            const item = document.createElement("li");
            item.className = "lastRunItem";

            const link = document.createElement("a");
            link.className = "lastRunName";
            link.href = "SimReport.html?run=" + encodeURIComponent(run.name);
            link.textContent = run.name;

            const description = document.createElement("p");
            description.className = "lastRunDescription";
            description.textContent = run.description;

            item.append(link, description);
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

initializeLastRuns();
