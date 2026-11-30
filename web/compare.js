// Compare scenarios page: pick one saved run for Scenario 1 and one for Scenario 2.
// Saved runs come from GET /api/runs. Compare opens comparisonReport.html.

const SELECTION_KEY = "bakery.comparisonSelection";

document.addEventListener("DOMContentLoaded", async () => {
  const tabs = Array.from(document.querySelectorAll(".tab"));
  const panels = Array.from(document.querySelectorAll(".scenario-panel"));
  const error = document.getElementById("selection-error");
  const compareButton = document.getElementById("compare-button");
  let simulations = [];
  let loadError = "";
  let selection = readSelection();

  function readSelection() {
    try {
      const value = JSON.parse(localStorage.getItem(SELECTION_KEY));
      return value && typeof value === "object" && !Array.isArray(value) ? value : {};
    } catch {
      return {};
    }
  }

  function writeSelection() {
    try {
      localStorage.setItem(SELECTION_KEY, JSON.stringify(selection));
    } catch {
      // selections just won't be remembered in this browser
    }
  }

  function showError(message) {
    error.textContent = message;
    error.hidden = !message;
  }

  function findRun(id) {
    return simulations.find((simulation) => simulation.id === id);
  }

  // the same run cannot be both scenarios
  function pickedInOtherScenario(scenario, id) {
    return selection[scenario === "1" ? "2" : "1"] === id;
  }

  async function loadRuns() {
    const response = await fetch("/api/runs", { cache: "no-store" });
    if (response.status === 401) {
      window.location.href = "login.html";
      return [];
    }
    const data = await response.json().catch(() => null);
    if (!response.ok) {
      throw new Error(data && data.error ? data.error.message : "Something went wrong.");
    }
    return Array.isArray(data) ? data : [];
  }

  function render() {
    for (const container of document.querySelectorAll(".simulation-rows")) {
      const scenario = container.dataset.scenario;
      const selectedId = selection[scenario];
      container.replaceChildren();

      if (simulations.length === 0) {
        const empty = document.createElement("p");
        empty.className = "empty-state";
        empty.textContent = loadError || "No saved simulations yet. Run a simulation to save one.";
        container.append(empty);
        continue;
      }

      simulations.forEach((simulation) => {
        const id = simulation.id;
        const row = document.createElement("div");
        row.className = "row body simulation-row";
        row.setAttribute("role", "row");
        if (selectedId === id) row.classList.add("selected");

        [simulation.name, simulation.orderName, simulation.configName].forEach((value, index) => {
          const cell = document.createElement("span");
          cell.className = "c" + (index + 1);
          cell.setAttribute("role", "cell");
          cell.textContent = value || "";
          row.append(cell);
        });

        const actions = document.createElement("div");
        actions.className = "actions";
        const button = document.createElement("button");
        button.type = "button";
        const isSelected = selectedId === id;
        const taken = pickedInOtherScenario(scenario, id);
        button.textContent = isSelected ? "Selected" : "Select";
        button.setAttribute("aria-pressed", String(isSelected));
        button.disabled = taken;
        button.title = taken ? "This run is already selected for the other scenario." : "";
        button.addEventListener("click", () => {
          if (pickedInOtherScenario(scenario, id)) {
            showError("Choose a different run for each scenario.");
            return;
          }
          selection[scenario] = id;
          showError("");
          writeSelection();
          render();
        });
        actions.append(button);
        row.append(actions);
        container.append(row);
      });
    }
  }

  tabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      const active = tab.id === "scenario-1-tab" ? "1" : "2";
      tabs.forEach((candidate) => {
        const selected = candidate === tab;
        candidate.classList.toggle("active", selected);
        candidate.setAttribute("aria-selected", String(selected));
      });
      panels.forEach((panel) => {
        panel.hidden = panel.id !== `scenario-${active}-panel`;
      });
    });
  });

  compareButton.addEventListener("click", () => {
    if (!selection["1"] || !selection["2"]) {
      showError("Select one saved simulation in Scenario 1 and one in Scenario 2.");
      return;
    }
    if (selection["1"] === selection["2"]) {
      showError("Choose a different run for each scenario.");
      return;
    }
    if (!findRun(selection["1"]) || !findRun(selection["2"])) {
      showError("A selected simulation is no longer available. Choose both scenarios again.");
      return;
    }
    window.location.href = "comparisonReport.html?s1=" + encodeURIComponent(selection["1"]) +
      "&s2=" + encodeURIComponent(selection["2"]);
  });

  try {
    simulations = await loadRuns();
  } catch (problem) {
    loadError = "Could not load saved simulations: " + problem.message;
  }

  // forget picks for runs that no longer exist
  for (const scenario of ["1", "2"]) {
    if (selection[scenario] && !findRun(selection[scenario])) delete selection[scenario];
  }
  writeSelection();
  render();
});
