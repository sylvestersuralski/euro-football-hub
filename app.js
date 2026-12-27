const DATA_URL = "data/football.json";
const elements = {
  leagueSelect: document.querySelector("#league-select"),
  leagueName: document.querySelector("#league-name"),
  leagueSubtitle: document.querySelector("#league-subtitle"),
  leagueEmblem: document.querySelector("#league-emblem"),
  leagueStatus: document.querySelector("#league-status"),
  standingsBody: document.querySelector("#standings-body"),
  updated: document.querySelector("#data-updated"),
  date: document.querySelector("#local-date"),
  entityA: document.querySelector("#entity-a"),
  entityB: document.querySelector("#entity-b"),
  results: document.querySelector("#comparison-results"),
  tabs: [...document.querySelectorAll(".compare-tab")]
};

let dataset = { leagues: [], players: [], fetched_at: null };
let compareMode = "clubs";

const escapeHtml = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
})[char]);

function formatUpdated(value) {
  if (!value) return "Data source not configured yet";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Update time unavailable";
  return `Data checked ${new Intl.DateTimeFormat("en-GB", {
    timeZone: "Europe/Copenhagen", dateStyle: "medium", timeStyle: "short"
  }).format(date)} Copenhagen time`;
}

function setDate() {
  elements.date.textContent = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Europe/Copenhagen", weekday: "short", day: "numeric", month: "short"
  }).format(new Date());
}

function setLeagueOptions() {
  const available = dataset.leagues || [];
  elements.leagueSelect.innerHTML = "";
  if (!available.length) {
    elements.leagueSelect.add(new Option("No leagues loaded yet", ""));
    renderEmptyTable("League data will appear after a free API key is added to the repository settings.");
    return;
  }
  available.forEach((league, index) => {
    const option = new Option(`${league.country} · ${league.name}`, String(index));
    elements.leagueSelect.add(option);
  });
  const readyIndex = available.findIndex((league) => league.standings?.length);
  elements.leagueSelect.selectedIndex = Math.max(0, readyIndex);
  renderLeague(available[Math.max(0, readyIndex)]);
}

function renderEmptyTable(message) {
  elements.leagueName.textContent = "League table";
  elements.leagueSubtitle.textContent = "Current season · Europe";
  elements.leagueEmblem.textContent = "⚽";
  elements.leagueStatus.textContent = "Awaiting provider data";
  renderTableMessage(message);
}

function renderTableMessage(message) {
  elements.standingsBody.innerHTML = `<tr><td class="empty-state" colspan="9">${escapeHtml(message)}</td></tr>`;
}

function imageTag(url, className = "club-icon") {
  try {
    const parsed = new URL(url);
    if (parsed.protocol !== "https:") return "";
    return `<img class="${className}" src="${escapeHtml(parsed.href)}" alt="" loading="lazy">`;
  } catch (error) {
    if (error instanceof TypeError) return "";
    throw error;
  }
}

function renderLeague(league) {
  if (!league) {
    renderEmptyTable("No leagues are available in the latest data snapshot.");
    return;
  }
  elements.leagueName.textContent = league.name;
  elements.leagueSubtitle.textContent = `${league.country} · ${league.season || "Current season"}`;
  elements.leagueEmblem.innerHTML = league.logo
    ? imageTag(league.logo)
    : "⚽";
  const rows = league.standings || [];
  elements.leagueStatus.textContent = rows.length
    ? `${rows.length} clubs · ${league.updated_at ? formatUpdated(league.updated_at) : "Daily data"}`
    : (league.status || "Standings not available");
  if (!rows.length) {
    renderTableMessage(league.status || "The provider has no table for this league yet.");
    return;
  }
  elements.standingsBody.innerHTML = rows.map((row) => {
    const form = (row.form || "").slice(-5).split("").map((result) =>
      `<span class="form-chip ${escapeHtml(result)}">${escapeHtml(result)}</span>`
    ).join("");
    const logo = row.logo
      ? imageTag(row.logo)
      : `<span class="club-icon" aria-hidden="true"></span>`;
    return `<tr>
      <td class="club-rank">${escapeHtml(row.rank)}</td>
      <td><span class="club-cell">${logo}<span class="club-name">${escapeHtml(row.team)}</span></span></td>
      <td>${escapeHtml(row.played)}</td><td>${escapeHtml(row.wins)}</td><td>${escapeHtml(row.draws)}</td>
      <td>${escapeHtml(row.losses)}</td><td>${Number(row.goal_difference) > 0 ? "+" : ""}${escapeHtml(row.goal_difference)}</td>
      <td class="points-cell">${escapeHtml(row.points)}</td><td><span class="form-list">${form}</span></td>
    </tr>`;
  }).join("");
}

function populateComparisonOptions() {
  const items = compareMode === "clubs"
    ? (dataset.leagues || []).flatMap((league) => (league.standings || []).map((club) => ({
      ...club, league: league.name, country: league.country, type: "club"
    })))
    : (dataset.players || []);
  const previousA = elements.entityA.value;
  const previousB = elements.entityB.value;
  [elements.entityA, elements.entityB].forEach((select, side) => {
    select.innerHTML = "";
    select.add(new Option(compareMode === "clubs" ? "Choose a club" : "Choose a player", ""));
    items.forEach((item, index) => {
      const label = compareMode === "clubs"
        ? `${item.team} · ${item.league}`
        : `${item.name} · ${item.team}`;
      select.add(new Option(label, String(index)));
    });
    const previous = side === 0 ? previousA : previousB;
    if (previous && Number(previous) < items.length) select.value = previous;
  });
  updateComparison();
}

function pairedMetric(label, left, right) {
  const leftNumber = Number(left) || 0;
  const rightNumber = Number(right) || 0;
  const total = leftNumber + rightNumber;
  const leftWidth = total ? Math.max(5, Math.round(leftNumber / total * 100)) : 50;
  const rightWidth = total ? Math.max(5, 100 - leftWidth) : 50;
  return `<div class="metric-row">
    <span class="metric-value">${escapeHtml(left ?? "—")}<span class="metric-track"><span style="--fill:${leftWidth}%"></span></span></span>
    <span class="metric-label">${escapeHtml(label)}</span>
    <span class="metric-value">${escapeHtml(right ?? "—")}<span class="metric-track"><span style="--fill:${rightWidth}%"></span></span></span>
  </div>`;
}

function renderClubComparison(left, right) {
  const fields = [
    ["Points", "points", (value) => value ?? "—"],
    ["Wins", "wins", (value) => value ?? "—"],
    ["Goals scored", "goals_for", (value) => value ?? "—"],
    ["Goal difference", "goal_difference", (value) => value > 0 ? `+${value}` : value ?? "—"]
  ];
  const heading = (club) => `<div class="comparison-entity">${imageTag(club.logo, "comparison-logo")}
    <div><h3>${escapeHtml(club.team)}</h3><p>${escapeHtml(club.league)} · ${escapeHtml(club.country)}</p></div>
  </div>`;
  return `<div class="comparison-board">
    <div class="comparison-headings">${heading(left)}<span></span>${heading(right)}</div>
    ${fields.map(([label, key, format]) => pairedMetric(label, format(left[key]), format(right[key]))).join("")}
  </div>`;
}

function renderPlayerComparison(left, right) {
  const metrics = [["Goals", "goals"], ["Assists", "assists"], ["Appearances", "appearances"], ["Rating", "rating"]];
  const heading = (player) => `<div class="comparison-entity">${imageTag(player.photo, "comparison-logo")}
    <div><h3>${escapeHtml(player.name)}</h3><p>${escapeHtml(player.team)} · ${escapeHtml(player.league)}</p></div>
  </div>`;
  return `<div class="comparison-board">
    <div class="comparison-headings">${heading(left)}<span></span>${heading(right)}</div>
    ${metrics.map(([label, key]) => pairedMetric(label, left[key] ?? "—", right[key] ?? "—")).join("")}
  </div>`;
}

function updateComparison() {
  const source = compareMode === "clubs"
    ? (dataset.leagues || []).flatMap((league) => (league.standings || []).map((club) => ({
      ...club, league: league.name, country: league.country, type: "club"
    })))
    : (dataset.players || []);
  const left = source[Number(elements.entityA.value)];
  const right = source[Number(elements.entityB.value)];
  if (!left || !right) {
    const message = compareMode === "clubs"
      ? "Pick two clubs to compare their season stats."
      : "Pick two players to compare their season stats.";
    elements.results.innerHTML = `<div class="comparison-empty"><span class="comparison-empty-icon" aria-hidden="true">↔</span><p>${message}</p></div>`;
    return;
  }
  if (compareMode === "clubs" && left.team === right.team && left.league === right.league) {
    elements.results.innerHTML = `<div class="comparison-empty"><p>Choose two different clubs to compare.</p></div>`;
    return;
  }
  elements.results.innerHTML = compareMode === "clubs"
    ? renderClubComparison(left, right)
    : renderPlayerComparison(left, right);
}

async function loadData() {
  setDate();
  try {
    const response = await fetch(`${DATA_URL}?v=${Date.now()}`, { cache: "no-store" });
    if (!response.ok) throw new Error(`Data request failed (${response.status})`);
    dataset = await response.json();
    elements.updated.textContent = formatUpdated(dataset.fetched_at);
    setLeagueOptions();
    populateComparisonOptions();
  } catch (error) {
    elements.updated.textContent = "Could not load the latest data";
    renderEmptyTable("The data snapshot could not be loaded. Please try again later.");
    console.error("Touchline data load failed:", error);
  }
}

elements.leagueSelect.addEventListener("change", () => {
  renderLeague(dataset.leagues[Number(elements.leagueSelect.value)]);
});
elements.entityA.addEventListener("change", updateComparison);
elements.entityB.addEventListener("change", updateComparison);
elements.tabs.forEach((tab) => tab.addEventListener("click", () => {
  compareMode = tab.dataset.mode;
  elements.tabs.forEach((button) => {
    const active = button === tab;
    button.classList.toggle("active", active);
    button.setAttribute("aria-selected", String(active));
  });
  populateComparisonOptions();
}));

loadData();
