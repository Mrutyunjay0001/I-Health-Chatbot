import json
import os
import re
import urllib.error
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


APP_DIR = Path(__file__).resolve().parent
OPENAI_API_URL = "https://api.openai.com/v1/responses"
DEFAULT_MODEL = os.environ.get("OPENAI_MODEL", "gpt-5.5")

STOP_WORDS = {
    "i", "am", "is", "are", "was", "were", "have", "has", "had", "with", "and", "or", "the", "a", "an",
    "to", "of", "in", "on", "for", "my", "me", "it", "this", "that", "since", "from", "feel", "feeling",
    "very", "really", "also", "been", "being", "as", "at", "by", "about", "into", "than", "then"
}

SOURCE_MAP = {
    "medline": {"name": "MedlinePlus", "url": "https://medlineplus.gov/healthtopics.html"},
    "cdc": {"name": "CDC", "url": "https://www.cdc.gov/health-topics.html"},
    "mayo": {"name": "Mayo Clinic", "url": "https://www.mayoclinic.org/diseases-conditions"},
    "nhs": {"name": "NHS", "url": "https://www.nhs.uk/conditions/"},
    "who": {"name": "WHO", "url": "https://www.who.int/news-room/fact-sheets"},
    "aha": {
        "name": "American Heart Association",
        "url": "https://www.heart.org/en/health-topics/heart-attack/warning-signs-of-a-heart-attack",
    },
}

EMERGENCY_RULES = [
    (re.compile(r"\b(chest pain|chest pressure|crushing chest|heart attack|pain.*left arm|sweating.*chest)\b", re.I),
     "Possible heart attack or acute cardiac problem. Call emergency services now."),
    (re.compile(r"\b(face droop|arm weakness|speech trouble|slurred speech|one side weak|stroke|sudden confusion)\b", re.I),
     "Possible stroke symptoms. Time matters. Call emergency services now."),
    (re.compile(r"\b(throat closing|swollen tongue|swollen lips|anaphylaxis|hives.*breathing|severe allergic)\b", re.I),
     "Possible severe allergic reaction. Use prescribed epinephrine if available and call emergency services."),
    (re.compile(r"\b(can'?t breathe|cannot breathe|blue lips|gasping|unconscious|not waking|heavy bleeding)\b", re.I),
     "Potential life-threatening emergency. Call emergency services immediately."),
    (re.compile(r"\b(stiff neck.*fever|fever.*stiff neck|worst headache|sudden severe headache|purple rash)\b", re.I),
     "Possible serious infection or neurologic emergency. Seek emergency care now."),
]

SYNONYMS = {
    "pee": "urination",
    "urine": "urination",
    "sugar": "glucose",
    "breathless": "shortness breath",
    "breathlessness": "shortness breath",
    "tummy": "abdominal",
    "belly": "abdominal",
    "stomach": "abdominal",
    "bp": "blood pressure",
    "rash": "skin rash",
    "cold": "runny nose congestion sore throat",
}


def normalize(text):
    text = text.lower()
    for original, replacement in SYNONYMS.items():
        text = re.sub(rf"\b{re.escape(original)}\b", replacement, text)
    return re.sub(r"[^a-z0-9\s.-]", " ", text)


def stem(token):
    for suffix in ("ing", "ed", "es", "s"):
        if len(token) > 5 and token.endswith(suffix):
            return token[: -len(suffix)]
    return token


def tokenize(text):
    return [stem(word) for word in normalize(text).split() if word and word not in STOP_WORDS]


def age_group(age):
    try:
      age_value = float(age)
    except (TypeError, ValueError):
      return "unknown"
    if age_value < 0.25:
        return "infant under 3 months"
    if age_value < 2:
        return "infant or toddler"
    if age_value < 12:
        return "child"
    if age_value < 18:
        return "teen"
    if age_value >= 65:
        return "older adult"
    return "adult"


def load_knowledge_base():
    kb_text = (APP_DIR / "knowledge-base.js").read_text(encoding="utf-8")
    match = re.search(r"window\.I_HEALTH_KB\s*=\s*(\[.*?\]);", kb_text, re.S)
    if not match:
        raise RuntimeError("Could not locate window.I_HEALTH_KB in knowledge-base.js")

    js_array = match.group(1)
    js_array = re.sub(
        r"(\s*)(name|urgency|symptoms|keywords|riskGroups|explanation|causes|treatment|redFlags|sources)\s*:",
        r'\1"\2":',
        js_array,
    )

    def replace_sources(source_match):
        source_names = [name.strip() for name in source_match.group(1).split(",") if name.strip()]
        return '"sources": ' + json.dumps([SOURCE_MAP[name] for name in source_names])

    js_array = re.sub(r'"sources"\s*:\s*\[([a-z,\s]+)\]', replace_sources, js_array)
    return json.loads(js_array)


CONDITIONS = load_knowledge_base()


def extract_nlp_features(symptoms, context):
    normalized = normalize(symptoms)
    token_list = tokenize(symptoms)
    features = {
        "tokens": token_list[:40],
        "symptom_entities": [],
        "duration": context.get("duration") or "not provided",
        "age_group": age_group(context.get("age")),
        "sex_or_gender": context.get("gender") or "not provided",
        "severity": context.get("severity") or "not provided",
    }

    entity_terms = [
        "fever", "cough", "pain", "rash", "vomiting", "diarrhea", "headache", "dizziness", "fatigue",
        "shortness breath", "chest pressure", "yellow eyes", "dark urine", "burning urination",
        "swelling", "confusion", "bleeding", "sore throat", "runny nose", "wheezing",
    ]
    for term in entity_terms:
        if term in normalized:
            features["symptom_entities"].append(term)
    return features


def score_condition(symptoms, condition, context, query_tokens):
    text = normalize(symptoms)
    score = 0
    matched = []

    for symptom in condition["symptoms"]:
        phrase = normalize(symptom)
        if phrase in text:
            score += 8 + len(phrase.split())
            matched.append(symptom)
            continue
        raw_parts = [part for part in normalize(phrase).split() if part not in STOP_WORDS]
        parts = [part for part in tokenize(phrase) if len(part) > 3]
        overlap = len([part for part in parts if part in query_tokens])
        if (len(raw_parts) == 1 and overlap == 1) or (len(raw_parts) > 1 and overlap >= 2):
            score += overlap * 2
            matched.append(symptom)

    for keyword in condition["keywords"]:
        if normalize(keyword) in text:
            score += 4

    try:
        age = float(context.get("age"))
    except (TypeError, ValueError):
        age = None

    risk_groups = condition.get("riskGroups", [])
    if age is not None and age >= 65 and "older adults" in risk_groups:
        score += 4
    if age is not None and age < 12 and "children" in risk_groups:
        score += 4
    if age is not None and age < 0.25 and "infants" in risk_groups:
        score += 8
    if context.get("gender") == "female" and "female" in risk_groups:
        score += 3
    if context.get("gender") == "male" and "male" in risk_groups:
        score += 3

    try:
        severity = int(context.get("severity"))
    except (TypeError, ValueError):
        severity = None
    if severity and severity >= 8 and condition["urgency"] in {"high", "emergency"}:
        score += 4

    condition_copy = dict(condition)
    condition_copy["score"] = score
    condition_copy["matched"] = sorted(set(matched))[:6]
    return condition_copy


def retrieve(symptoms, context, top_k=4):
    query_tokens = set(tokenize(symptoms))
    ranked = [
        condition
        for condition in (score_condition(symptoms, condition, context, query_tokens) for condition in CONDITIONS)
        if condition["score"] > 0
    ]
    ranked.sort(key=lambda item: item["score"], reverse=True)
    top_score = ranked[0]["score"] if ranked else 0
    return [item for item in ranked if item["score"] >= 16 or item["score"] >= top_score * 0.45][:top_k]


def detect_emergencies(symptoms, context):
    text = f"{symptoms} {context.get('duration', '')}"
    alerts = [message for pattern, message in EMERGENCY_RULES if pattern.search(text)]
    try:
        age = float(context.get("age"))
    except (TypeError, ValueError):
        age = None
    if age is not None and age < 0.25 and re.search(r"\b(fever|temperature|hot|100.4|38)\b", symptoms, re.I):
        alerts.append("A baby under 3 months with fever needs urgent medical evaluation.")
    return sorted(set(alerts))


def build_prompt(symptoms, context, features, retrieved, alerts):
    rag_context = json.dumps(retrieved, indent=2)
    return (
        "You are a careful health triage assistant for educational use, not a doctor. "
        "Use only the retrieved context. Do not invent diseases, medicines, doses, or certainty. "
        "If emergency alerts are present, lead with emergency care advice. "
        "Return concise HTML using h3, p, ul, and li tags. Include sections: Possible conditions, "
        "Cause reasoning, Potential treatment path, Red flags, Follow-up questions, Disclaimer.\n\n"
        f"Patient context: {json.dumps(context)}\n"
        f"NLP features: {json.dumps(features)}\n"
        f"Emergency alerts: {json.dumps(alerts)}\n"
        f"User symptoms: {symptoms}\n"
        f"Retrieved RAG context:\n{rag_context}"
    )


def call_openai_llm(prompt):
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return None, "OPENAI_API_KEY not set; used local RAG fallback."

    payload = {
        "model": DEFAULT_MODEL,
        "input": prompt,
        "max_output_tokens": 900,
    }
    request = urllib.request.Request(
        OPENAI_API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        return None, f"LLM call failed; used local RAG fallback. Detail: {exc}"

    output_text = data.get("output_text")
    if output_text:
        return output_text, "Generated with OpenAI Responses API over retrieved local context."

    parts = []
    for item in data.get("output", []):
        for content in item.get("content", []):
            if content.get("type") in {"output_text", "text"} and content.get("text"):
                parts.append(content["text"])
    return ("\n".join(parts) if parts else None), "Generated with OpenAI Responses API over retrieved local context."


def html_escape(value):
    return (
        str(value)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#039;")
    )


def list_html(items):
    return "<ul>" + "".join(f"<li>{html_escape(item)}</li>" for item in items) + "</ul>"


def fallback_html(context, features, retrieved, alerts):
    if not retrieved:
        return (
            "<p>I could not find a confident match in the retrieved health library. "
            "Please add symptom location, duration, severity, medicines, allergies, pregnancy status, and known conditions.</p>"
            "<p><strong>Safety:</strong> If symptoms are severe, sudden, worsening, or worrying, contact a licensed clinician or emergency service.</p>"
        )

    blocks = []
    if alerts:
        blocks.append('<p><span class="severity emergency">Emergency warning</span></p>' + list_html(alerts))

    blocks.append(
        f"<p><strong>NLP features:</strong> age group {html_escape(features['age_group'])}; "
        f"entities: {html_escape(', '.join(features['symptom_entities']) or 'none extracted')}; "
        f"tokens: {html_escape(', '.join(features['tokens'][:12]))}.</p>"
    )
    blocks.append("<h3>Retrieved RAG Matches</h3>")

    for condition in retrieved:
        source_text = ", ".join(f"{source['name']}: {source['url']}" for source in condition["sources"])
        blocks.append(
            f"<article class=\"condition\">"
            f"<h3>{html_escape(condition['name'])}</h3>"
            f"<p><strong>RAG score:</strong> {condition['score']} | <strong>Urgency:</strong> {html_escape(condition['urgency'])}</p>"
            f"<p><strong>Why it may fit:</strong> {html_escape(condition['explanation'])}</p>"
            f"<p><strong>Matched symptoms:</strong> {html_escape(', '.join(condition['matched']) or 'general symptom overlap')}</p>"
            f"<p><strong>Common causes:</strong></p>{list_html(condition['causes'])}"
            f"<p><strong>Potential treatment path:</strong></p>{list_html(condition['treatment'])}"
            f"<p><strong>Red flags:</strong></p>{list_html(condition['redFlags'])}"
            f"<p class=\"sources\"><strong>Sources:</strong> {html_escape(source_text)}</p>"
            f"</article>"
        )

    blocks.append(
        "<p><strong>Disclaimer:</strong> This is educational RAG/NLP triage, not a diagnosis. "
        "A clinician may need vitals, exam, labs, ECG, imaging, or other tests.</p>"
    )
    return "".join(blocks)


def analyze(payload):
    symptoms = (payload.get("symptoms") or "").strip()
    context = payload.get("context") or {}
    features = extract_nlp_features(symptoms, context)
    retrieved = retrieve(symptoms, context)
    alerts = detect_emergencies(symptoms, context)
    prompt = build_prompt(symptoms, context, features, retrieved, alerts)
    llm_html, llm_status = call_openai_llm(prompt)
    return {
        "mode": "rag-llm" if llm_html else "rag-nlp-fallback",
        "llmStatus": llm_status,
        "features": features,
        "retrieved": retrieved,
        "alerts": alerts,
        "answerHtml": llm_html or fallback_html(context, features, retrieved, alerts),
    }


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(APP_DIR), **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_POST(self):
        if self.path != "/api/analyze":
            self.send_error(404, "Not found")
            return
        length = int(self.headers.get("Content-Length", "0"))
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            response = analyze(payload)
            body = json.dumps(response).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except Exception as exc:
            body = json.dumps({"error": str(exc)}).encode("utf-8")
            self.send_response(500)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/status":
            response = {
                "nlp": True,
                "rag": True,
                "llm": bool(os.environ.get("OPENAI_API_KEY")),
                "model": DEFAULT_MODEL,
                "message": "LLM enabled" if os.environ.get("OPENAI_API_KEY") else "LLM ready but disabled until OPENAI_API_KEY is set",
            }
            body = json.dumps(response).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()


def main():
    port = int(os.environ.get("PORT", "8770"))
    server = ThreadingHTTPServer(("localhost", port), Handler)
    print(f"I Health Chatbot RAG/NLP/LLM server running at http://localhost:{port}")
    print("Set OPENAI_API_KEY to enable the LLM generation step; otherwise local RAG fallback is used.")
    server.serve_forever()


if __name__ == "__main__":
    main()
