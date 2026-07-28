const messages = document.querySelector("#messages");
const form = document.querySelector("#chatForm");
const symptomInput = document.querySelector("#symptomInput");
const ageInput = document.querySelector("#ageInput");
const genderInput = document.querySelector("#genderInput");
const durationInput = document.querySelector("#durationInput");
const severityInput = document.querySelector("#severityInput");
const clearButton = document.querySelector("#clearButton");
const pipelineStatus = document.querySelector("#pipelineStatus");

const emergencyRules = [
  {
    pattern: /\b(chest pain|chest pressure|crushing chest|heart attack|pain.*left arm|sweating.*chest|shortness of breath.*chest)\b/i,
    message: "Possible heart attack or acute cardiac problem. Call emergency services now."
  },
  {
    pattern: /\b(face droop|arm weakness|speech trouble|slurred speech|one side weak|stroke|sudden confusion|sudden vision loss)\b/i,
    message: "Possible stroke symptoms. Time matters. Call emergency services now."
  },
  {
    pattern: /\b(throat closing|swollen tongue|swollen lips|anaphylaxis|severe allergic|wheezing after|hives.*breathing)\b/i,
    message: "Possible severe allergic reaction. Use prescribed epinephrine if available and call emergency services."
  },
  {
    pattern: /\b(can'?t breathe|cannot breathe|blue lips|gasping|severe breathing|unconscious|not waking|seizure lasting|heavy bleeding)\b/i,
    message: "Potential life-threatening emergency. Call emergency services immediately."
  },
  {
    pattern: /\b(stiff neck.*fever|fever.*stiff neck|worst headache|sudden severe headache|confusion.*fever|purple rash)\b/i,
    message: "Possible serious infection or neurologic emergency. Seek emergency care now."
  }
];

const stopWords = new Set([
  "i", "am", "is", "are", "was", "were", "have", "has", "had", "with", "and", "or", "the", "a", "an",
  "to", "of", "in", "on", "for", "my", "me", "it", "this", "that", "since", "from", "feel", "feeling"
]);

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

function normalize(value) {
  return String(value).toLowerCase().replace(/[^a-z0-9\s.-]/g, " ");
}

function tokens(value) {
  return normalize(value).split(/\s+/).filter((word) => word && !stopWords.has(word));
}

function ageGroup(age) {
  if (!Number.isFinite(age)) return "unknown";
  if (age < 0.25) return "infant under 3 months";
  if (age < 2) return "infant or toddler";
  if (age < 12) return "child";
  if (age < 18) return "teen";
  if (age >= 65) return "older adult";
  return "adult";
}

function patientContext() {
  const age = Number(ageInput.value);
  return {
    age,
    ageGroup: ageGroup(age),
    gender: genderInput.value || "not provided",
    duration: durationInput.value.trim(),
    severity: Number(severityInput.value)
  };
}

function scoreCondition(query, condition, context) {
  const text = normalize(query);
  const queryTokens = new Set(tokens(query));
  let score = 0;
  const matched = [];

  condition.symptoms.forEach((symptom) => {
    const phrase = normalize(symptom);
    if (text.includes(phrase)) {
      score += 7 + phrase.split(/\s+/).length;
      matched.push(symptom);
      return;
    }
    const rawParts = phrase.split(/\s+/).filter((part) => !stopWords.has(part));
    const parts = rawParts.filter((part) => part.length > 3);
    const overlap = parts.filter((part) => queryTokens.has(part)).length;
    if ((rawParts.length === 1 && overlap === 1) || (rawParts.length > 1 && overlap >= 2)) {
      score += overlap * 2;
      matched.push(symptom);
    }
  });

  condition.keywords.forEach((keyword) => {
    const phrase = normalize(keyword);
    if (text.includes(phrase)) score += 4;
  });

  if (context.age >= 65 && condition.riskGroups.includes("older adults")) score += 4;
  if (context.age < 12 && condition.riskGroups.includes("children")) score += 4;
  if (context.age < 0.25 && condition.riskGroups.includes("infants")) score += 8;
  if (context.gender === "female" && condition.riskGroups.includes("female")) score += 3;
  if (context.gender === "male" && condition.riskGroups.includes("male")) score += 3;
  if (Number.isFinite(context.severity) && context.severity >= 8 && ["high", "emergency"].includes(condition.urgency)) score += 4;

  return { ...condition, score, matched: [...new Set(matched)].slice(0, 6) };
}

function detectEmergency(query, context) {
  const text = `${query} ${context.duration}`;
  const alerts = emergencyRules.filter((rule) => rule.pattern.test(text)).map((rule) => rule.message);
  if (context.age < 0.25 && /\b(fever|temperature|hot|100.4|38)\b/i.test(query)) {
    alerts.push("A baby under 3 months with fever needs urgent medical evaluation.");
  }
  return [...new Set(alerts)];
}

function findMatches(query, context) {
  const ranked = window.I_HEALTH_KB
    .map((condition) => scoreCondition(query, condition, context))
    .filter((condition) => condition.score > 0)
    .sort((a, b) => b.score - a.score);

  const topScore = ranked[0]?.score || 0;
  return ranked
    .filter((condition) => condition.score >= 16 || condition.score >= topScore * 0.45)
    .slice(0, 4);
}

function certaintyLabel(score) {
  if (score >= 24) return "strong match";
  if (score >= 13) return "possible match";
  return "weak match";
}

function urgencyText(urgency) {
  const labels = {
    low: "Usually non-urgent",
    medium: "Needs monitoring or clinic care",
    high: "Prompt medical care recommended",
    emergency: "Emergency red flag"
  };
  return labels[urgency] || "Needs clinical review";
}

function list(items) {
  return `<ul>${items.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul>`;
}

function sourceLinks(condition) {
  return condition.sources
    .map((source) => `<a href="${escapeHtml(source.url)}" target="_blank" rel="noreferrer">${escapeHtml(source.name)}</a>`)
    .join(", ");
}

function sanitizeAssistantHtml(html) {
  const allowedTags = new Set(["ARTICLE", "BR", "CODE", "DIV", "EM", "H2", "H3", "LI", "OL", "P", "SPAN", "STRONG", "UL", "A"]);
  const allowedClasses = new Set(["condition", "score", "sources", "severity", "low", "medium", "high", "emergency"]);
  const template = document.createElement("template");
  template.innerHTML = String(html || "");

  template.content.querySelectorAll("*").forEach((node) => {
    if (!allowedTags.has(node.tagName)) {
      node.replaceWith(...node.childNodes);
      return;
    }

    [...node.attributes].forEach((attr) => {
      const name = attr.name.toLowerCase();
      if (node.tagName === "A" && name === "href") {
        const href = node.getAttribute("href") || "";
        if (!/^https?:\/\//i.test(href)) node.removeAttribute("href");
        return;
      }
      if (node.tagName === "A" && (name === "target" || name === "rel")) return;
      if (name === "class") {
        const classes = attr.value.split(/\s+/).filter((item) => allowedClasses.has(item));
        if (classes.length) node.setAttribute("class", classes.join(" "));
        else node.removeAttribute("class");
        return;
      }
      node.removeAttribute(attr.name);
    });

    if (node.tagName === "A") {
      node.setAttribute("target", "_blank");
      node.setAttribute("rel", "noreferrer");
    }
  });

  return template.innerHTML;
}

function buildConditionCard(condition) {
  return `
    <article class="condition">
      <div class="condition-head">
        <div>
          <h3>${escapeHtml(condition.name)}</h3>
          <span class="severity ${condition.urgency}">${escapeHtml(urgencyText(condition.urgency))}</span>
        </div>
        <span class="score">${escapeHtml(certaintyLabel(condition.score))}</span>
      </div>
      <p><strong>Why it may fit:</strong> ${escapeHtml(condition.explanation)}</p>
      <p><strong>Matched symptoms:</strong> ${escapeHtml(condition.matched.length ? condition.matched.join(", ") : "general symptom overlap")}</p>
      <p><strong>Common causes:</strong></p>
      ${list(condition.causes)}
      <p><strong>Potential treatment or next steps:</strong></p>
      ${list(condition.treatment)}
      <p><strong>Seek care urgently if:</strong></p>
      ${list(condition.redFlags)}
      <p class="sources"><strong>Sources:</strong> ${sourceLinks(condition)}</p>
    </article>
  `;
}

function contextGuidance(context) {
  const items = [];
  if (context.ageGroup === "unknown") items.push("Enter age because infants, children, pregnancy-capable patients, and older adults need different triage thresholds.");
  if (context.ageGroup === "infant under 3 months") items.push("For babies under 3 months, do not rely on home care for fever or poor feeding; contact urgent pediatric care.");
  if (context.ageGroup === "child" || context.ageGroup === "teen") items.push("Avoid aspirin in children and teens unless a clinician specifically recommends it.");
  if (context.ageGroup === "older adult") items.push("Older adults can have serious illness with vague symptoms such as weakness, confusion, dizziness, or low appetite.");
  if (context.gender === "female" || context.gender === "transgender" || context.gender === "nonbinary") {
    items.push("If pregnancy is possible, mention it to a clinician before using medicines or imaging tests.");
  }
  if (!context.duration) items.push("Duration matters: sudden severe symptoms and symptoms lasting weeks need different care pathways.");
  if (!Number.isFinite(context.severity)) items.push("A 1-10 severity score helps separate home-care symptoms from symptoms needing prompt care.");
  return items;
}

function buildResponse(query) {
  const context = patientContext();
  const alerts = detectEmergency(query, context);
  const matches = findMatches(query, context);
  const guidance = contextGuidance(context);

  if (!matches.length) {
    return `
      <p>I could not find a confident match in the local condition library. Please add more detail: symptom location, onset, fever temperature, pain severity, medicines, allergies, pregnancy status, and known medical conditions.</p>
      ${guidance.length ? `<p><strong>Context notes:</strong></p>${list(guidance)}` : ""}
      <p class="sources"><strong>Reference library:</strong> MedlinePlus, CDC, Mayo Clinic, NHS, WHO, and American Heart Association public health pages.</p>
      <p><strong>Safety:</strong> If symptoms are severe, sudden, worsening, or worrying, contact a licensed clinician or emergency service.</p>
    `;
  }

  return `
    ${alerts.length ? `<p><span class="severity emergency">Emergency warning</span></p>${list(alerts)}` : ""}
    <p><strong>Patient context used:</strong> ${escapeHtml(context.ageGroup)}, sex/gender context: ${escapeHtml(context.gender)}, duration: ${escapeHtml(context.duration || "not provided")}, severity: ${escapeHtml(Number.isFinite(context.severity) ? `${context.severity}/10` : "not provided")}.</p>
    ${guidance.length ? `<p><strong>Personalized safety notes:</strong></p>${list(guidance)}` : ""}
    <div class="result-grid">
      ${matches.map(buildConditionCard).join("")}
    </div>
    <p><strong>Important:</strong> This is educational symptom triage, not a diagnosis. A clinician may need an exam, vitals, labs, ECG, imaging, or other tests.</p>
  `;
}

async function buildRagLlmResponse(query) {
  const context = patientContext();
  const response = await fetch("/api/analyze", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ symptoms: query, context })
  });

  if (!response.ok) {
    throw new Error(`RAG backend returned ${response.status}`);
  }

  const data = await response.json();
  if (data.error) {
    throw new Error(data.error);
  }

  const retrievedNames = (data.retrieved || []).map((item) => item.name).join(", ");
  const entities = data.features?.symptom_entities?.join(", ") || "none extracted";
  const mode = data.mode === "rag-llm" ? "RAG + LLM" : "RAG + NLP fallback";

  return `
    <p><span class="score">${escapeHtml(mode)}</span></p>
    <p><strong>Pipeline:</strong> NLP extracted entities (${escapeHtml(entities)}), RAG retrieved ${escapeHtml(retrievedNames || "no confident condition")}, then ${escapeHtml(data.llmStatus || "generated a grounded response")}.</p>
    ${sanitizeAssistantHtml(data.answerHtml)}
  `;
}

function addMessage(role, htmlOrText) {
  const message = document.createElement("article");
  message.className = `message ${role}`;
  message.innerHTML = role === "user" ? `<p>${escapeHtml(htmlOrText)}</p>` : htmlOrText;
  messages.append(message);
  message.scrollIntoView({ behavior: "smooth", block: "end" });
  return message;
}

function welcome() {
  messages.innerHTML = "";
  addMessage(
    "assistant",
    `
      <p>Hello. Enter age and sex/gender context, then describe symptoms in your own words. I will compare them with a wide local health library and explain possible conditions, common causes, treatment paths, and red flags.</p>
      <p><strong>RAG/NLP/LLM mode:</strong> When launched with <code>server.py</code>, I use backend NLP extraction, local RAG retrieval, and an optional LLM generation step. Without the backend, I use the browser fallback.</p>
      <p><strong>Call emergency services now</strong> for chest pressure, stroke signs, severe breathing trouble, severe allergic reaction, unconsciousness, heavy bleeding, or sudden worst headache.</p>
    `
  );
}

async function updatePipelineStatus() {
  if (!pipelineStatus) return;
  try {
    const response = await fetch("/api/status");
    if (!response.ok) throw new Error("backend unavailable");
    const status = await response.json();
    pipelineStatus.textContent = status.llm
      ? `Active: NLP -> RAG -> LLM (${status.model})`
      : `Active: NLP -> RAG; LLM ready when OPENAI_API_KEY is set (${status.model})`;
  } catch (error) {
    pipelineStatus.textContent = "Active: browser NLP-style matching; start server.py for backend RAG + LLM";
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const query = symptomInput.value.trim();
  if (!query) return;

  if (!ageInput.value || !genderInput.value) {
    addMessage("assistant", "<p>Please enter age and sex/gender context first. Those details materially change safer triage guidance.</p>");
    return;
  }

  addMessage("user", query);
  const pending = addMessage("assistant", "<p>Running NLP extraction, RAG retrieval, and LLM generation when available...</p>");
  try {
    pending.innerHTML = await buildRagLlmResponse(query);
  } catch (error) {
    pending.innerHTML = `
      <p><span class="score">Browser fallback</span></p>
      <p><strong>Backend note:</strong> ${escapeHtml(error.message)}. Using local NLP-style matching in the browser.</p>
      ${buildResponse(query)}
    `;
  }
  symptomInput.value = "";
});

document.querySelectorAll("[data-example]").forEach((button) => {
  button.addEventListener("click", () => {
    symptomInput.value = button.dataset.example;
    symptomInput.focus();
  });
});

clearButton.addEventListener("click", welcome);

welcome();
updatePipelineStatus();
