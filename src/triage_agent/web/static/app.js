const form = document.getElementById("form");
const submitButton = document.getElementById("submit");
const resultEl = document.getElementById("result");
const examplesEl = document.getElementById("examples");
const metricsEl = document.getElementById("metrics");

const ACTION_LABELS = {
  auto_resolve: "Auto-resolve",
  draft_for_review: "Draft for review",
  escalate: "Escalate",
};

const escapeHtml = (value) =>
  String(value).replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[char]);

async function getJson(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) throw new Error(`${response.status} ${response.statusText}`);
  return response.json();
}

function renderMetrics(report) {
  const items = [
    ["Classification", report.classification_accuracy],
    ["Action", report.action_accuracy],
    ["Escalation recall", report.escalation_recall],
  ];
  metricsEl.innerHTML = items
    .map(
      ([label, value]) =>
        `<div><div class="metric-value">${Math.round(value * 100)}%</div>` +
        `<div class="metric-label">${escapeHtml(label)}</div></div>`
    )
    .join("");
}

function renderExamples(cases) {
  examplesEl.innerHTML = cases
    .map(
      (example, index) =>
        `<button type="button" class="example" data-index="${index}">` +
        `<span class="eid">${escapeHtml(example.id)}</span>${escapeHtml(example.subject)}</button>`
    )
    .join("");
  examplesEl.addEventListener("click", (event) => {
    const button = event.target.closest(".example");
    if (!button) return;
    const example = cases[Number(button.dataset.index)];
    form.subject.value = example.subject;
    form.body.value = example.body;
    form.customer_id.value = example.customer_id || "";
  });
}

function renderClassification(classification) {
  if (!classification) return "";
  const percent = Math.round(classification.confidence * 100);
  return (
    `<div class="fact"><b>Category</b>${escapeHtml(classification.category)}</div>` +
    `<div class="fact"><b>Priority</b>${escapeHtml(classification.priority)}</div>` +
    `<div class="fact"><b>Confidence</b>${classification.confidence.toFixed(2)}` +
    `<div class="bar"><span style="width:${percent}%"></span></div></div>`
  );
}

function renderDraft(draft) {
  if (!draft) return "";
  const sources = draft.sources.length
    ? `<div class="sources">Sources: ${escapeHtml(draft.sources.join(", "))}</div>`
    : "";
  return `<h3>Drafted reply</h3><div class="draft">${escapeHtml(draft.text)}${sources}</div>`;
}

function renderTrace(toolResults) {
  if (!toolResults.length) return "";
  const steps = toolResults
    .map(
      (result) =>
        `<div class="step"><div class="step-head">` +
        `<span class="dot${result.ok ? "" : " fail"}"></span>` +
        `<span class="step-name">${escapeHtml(result.name)}</span></div>` +
        `<pre>${escapeHtml(JSON.stringify(result.error ?? result.content, null, 2))}</pre></div>`
    )
    .join("");
  return `<h3>Tool trace</h3><div class="trace">${steps}</div>`;
}

function renderResult(run) {
  const overrides = run.overrides.length
    ? run.overrides.map((name) => `<span class="tag">${escapeHtml(name)}</span>`).join("")
    : `<span class="tag none">no policy overrides</span>`;
  resultEl.className = "";
  resultEl.innerHTML =
    `<div class="verdict ${escapeHtml(run.action)}">` +
    `<span class="verdict-action">${escapeHtml(ACTION_LABELS[run.action] || run.action)}</span>` +
    `<span class="verdict-reason">${escapeHtml(run.reason)}</span></div>` +
    `<div class="facts">${renderClassification(run.classification)}` +
    `<div class="fact"><b>Steps</b>${run.steps}</div></div>` +
    `<div class="overrides">${overrides}</div>` +
    renderDraft(run.draft) +
    renderTrace(run.tool_results);
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  submitButton.disabled = true;
  resultEl.className = "empty";
  resultEl.textContent = "Running agent loop…";
  try {
    const run = await getJson("/api/triage", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        subject: form.subject.value,
        body: form.body.value,
        customer_id: form.customer_id.value || null,
      }),
    });
    renderResult(run);
  } catch (error) {
    resultEl.className = "empty error";
    resultEl.textContent = `Request failed: ${error.message}`;
  } finally {
    submitButton.disabled = false;
  }
});

getJson("/api/examples").then(renderExamples).catch(() => {
  examplesEl.textContent = "Could not load examples.";
});
getJson("/api/eval").then(renderMetrics).catch(() => {
  metricsEl.textContent = "";
});
