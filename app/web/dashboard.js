let currentDays = 30;

async function loadDashboard(days = 30) {
  currentDays = days;
  const res = await fetch(`/api/v1/dashboard?days=${days}`);
  const data = await res.json();

  const ageMin = Math.floor(data.age_seconds / 60);
  const staleNote = data.stale ? " (stale > 60m)" : " (fresh)";
  document.getElementById("status-line").textContent =
    `Observed: ${data.observed_at} • Age: ${ageMin}m${staleNote}`;

  renderHeads(data.heads);
  renderChart(data.series);
  renderEvents(data.events);
}

function renderHeads(heads) {
  const x86 = heads.filter((h) => h.architecture === "x86_64");
  const container = document.getElementById("heads-grid");
  container.innerHTML = "";
  for (const head of x86) {
    const card = document.createElement("div");
    card.className = "kpi";
    card.innerHTML = `
      <h3>${head.stream} (x86_64)</h3>
      <div class="version">${head.version}</div>
      <div class="muted">Updated ${head.modified_at.slice(0, 10)}</div>
    `;
    container.appendChild(card);
  }
}

function renderChart(series) {
  const container = document.getElementById("chart");
  const maxTotal = Math.max(1, ...series.map((d) => d.stable + d.testing + d.next));
  const width = 900;
  const height = 160;
  const barW = Math.max(4, Math.floor((width - 20) / series.length) - 2);

  let bars = "";
  series.forEach((row, idx) => {
    const x = 10 + idx * (barW + 2);
    let y = height - 10;
    const segments = [
      ["stable", "#22c55e"],
      ["testing", "#38bdf8"],
      ["next", "#f59e0b"],
    ];
    for (const [key, color] of segments) {
      const h = Math.round((row[key] / maxTotal) * (height - 25));
      if (h > 0) {
        y -= h;
        bars += `<rect x="${x}" y="${y}" width="${barW}" height="${h}" fill="${color}"><title>${row.day} ${key}: ${row[key]}</title></rect>`;
      }
    }
  });

  container.innerHTML = `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Daily rollouts">${bars}</svg>`;
}

function renderEvents(events) {
  const tbody = document.getElementById("events-body");
  tbody.innerHTML = "";
  for (const ev of events.slice(0, 20)) {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${ev.committed_at.replace("T", " ").slice(0, 19)}</td>
      <td>${ev.stream}</td>
      <td><code>${ev.version || "-"}</code></td>
      <td><a href="${ev.url}" target="_blank" rel="noopener noreferrer">${ev.subject}</a></td>
    `;
    tbody.appendChild(tr);
  }
}

document.querySelectorAll(".range-controls button").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".range-controls button").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    loadDashboard(Number(btn.dataset.days));
  });
});

document.getElementById("ask-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const input = document.getElementById("question-input");
  const output = document.getElementById("ask-output");
  const badge = document.getElementById("ask-mode");

  output.textContent = "Searching evidence…";
  const res = await fetch("/api/v1/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question: input.value.trim() }),
  });
  const data = await res.json();
  badge.textContent = data.mode || "ready";

  const claimsHtml = (data.claims || [])
    .map((c) => `<li>${c.text}</li>`)
    .join("");
  const sourcesHtml = (data.sources || [])
    .map((s) => `<a class="source-chip" href="${s.url}" target="_blank" rel="noopener noreferrer">[${s.kind}] ${s.title}</a>`)
    .join("");

  output.innerHTML = `<ul>${claimsHtml}</ul><div class="sources-list">${sourcesHtml}</div>`;
});

loadDashboard(currentDays);