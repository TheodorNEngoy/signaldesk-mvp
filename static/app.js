async function api(url, opts = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  if (!res.ok) {
    const txt = await res.text();
    throw new Error(txt || `Request failed: ${res.status}`);
  }
  return res.json();
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text) node.textContent = text;
  return node;
}

function formatJson(obj) {
  return JSON.stringify(obj, null, 2);
}

async function loadIncidents() {
  const root = document.getElementById("incidents");
  root.innerHTML = "";

  const data = await api("/api/incidents");
  if (!data.incidents.length) {
    root.appendChild(el("p", "muted", "No incidents yet."));
    return;
  }

  for (const incident of data.incidents) {
    const card = el("div", "incident");
    card.appendChild(
      el(
        "h3",
        "",
        `#${incident.id} ${incident.event.service} (${incident.event.metric})`
      )
    );
    card.appendChild(
      el(
        "p",
        "muted",
        `${incident.event.message} | value=${incident.event.value} threshold=${incident.event.threshold}`
      )
    );

    const btnRow = el("div", "actions");

    const analyzeBtn = el("button", "", "Analyze");
    analyzeBtn.onclick = async () => {
      analyzeBtn.disabled = true;
      try {
        await api(`/api/incidents/${incident.id}/analyze`, { method: "POST", body: "{}" });
        await loadIncidents();
      } finally {
        analyzeBtn.disabled = false;
      }
    };
    btnRow.appendChild(analyzeBtn);

    const gitlabBtn = el("button", "", "Generate GitLab Draft");
    gitlabBtn.onclick = async () => {
      gitlabBtn.disabled = true;
      try {
        await api(`/api/incidents/${incident.id}/gitlab-draft`, { method: "POST", body: "{}" });
        await loadIncidents();
      } finally {
        gitlabBtn.disabled = false;
      }
    };
    btnRow.appendChild(gitlabBtn);

    card.appendChild(btnRow);

    if (incident.analysis) {
      const analysis = el("pre", "panel", formatJson(incident.analysis));
      card.appendChild(analysis);
    }

    if (incident.gitlab_artifacts) {
      const gl = el("pre", "panel", formatJson(incident.gitlab_artifacts));
      card.appendChild(gl);
    }

    root.appendChild(card);
  }
}

document.getElementById("event-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target;
  const formData = new FormData(form);
  const payload = Object.fromEntries(formData.entries());
  payload.value = Number(payload.value);
  payload.threshold = Number(payload.threshold);

  await api("/api/events", {
    method: "POST",
    body: JSON.stringify(payload),
  });

  form.reset();
  await loadIncidents();
});

document.getElementById("simulate-btn").addEventListener("click", async () => {
  await api("/api/simulate", { method: "POST", body: "{}" });
  await loadIncidents();
});

loadIncidents().catch((err) => {
  document.getElementById("incidents").textContent = `Error: ${err.message}`;
});
