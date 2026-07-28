# I Health Chatbot

I Health Chatbot is a browser-based RAG, NLP, and optional LLM symptom triage prototype for a resume or portfolio. It asks for age and sex/gender context, accepts natural-language symptoms, extracts symptom features with NLP, retrieves matching conditions from a local medical knowledge base, and can use an LLM to generate a grounded response from the retrieved context.

## Important Medical Note

This project is educational software and is not a medical device. It does not diagnose, prescribe, or replace a licensed clinician. Users should seek emergency care for severe, sudden, or life-threatening symptoms.

## Features

- Age and sex/gender intake before analysis
- NLP preprocessing with tokenization, simple stemming, synonym normalization, and symptom entity extraction
- Local RAG retrieval over a curated condition knowledge base
- Optional LLM answer generation using the OpenAI Responses API when `OPENAI_API_KEY` is set
- Safe local RAG fallback when no API key is configured
- Wide condition library covering mild illnesses and higher-risk issues
- Emergency red-flag detection for cardiac, stroke, allergic reaction, breathing, infection, and neurologic warning signs
- Cause, treatment, and urgent-care guidance for each possible match
- Public source links included in the response
- Static fallback files that can run locally or on GitHub Pages

## Run Locally

Recommended RAG/NLP/LLM server:

```bash
py server.py
```

Then open:

```text
http://localhost:8770
```

To enable the LLM generation step, set an API key before starting the server:

```bash
set OPENAI_API_KEY=your_api_key_here
py server.py
```

PowerShell:

```powershell
$env:OPENAI_API_KEY="your_api_key_here"
py server.py
```

Without an API key, the app still runs with local NLP and RAG fallback.

The backend defaults to `gpt-5.5` for the optional LLM step. Override it if needed:

```powershell
$env:OPENAI_MODEL="your_enabled_model"
py server.py
```

Static fallback mode:

```bash
py -m http.server 8000
```

## Publish To GitHub

Git and GitHub CLI were not available on this computer when the project was generated, so an online repository could not be created automatically.

To publish manually:

1. Install Git from https://git-scm.com/downloads.
2. Create a new GitHub repository named `I-Health-Chatbot`.
3. Upload these files or run:

```bash
git init
git add .
git commit -m "Initial I Health Chatbot"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/I-Health-Chatbot.git
git push -u origin main
```

4. In GitHub, open Settings > Pages, choose `Deploy from a branch`, select `main`, and save.

GitHub Pages can host the static fallback. The Python RAG/LLM backend needs a Python host such as Render, Railway, Fly.io, or a cloud VM.

Your resume repository link will look like:

```text
https://github.com/YOUR-USERNAME/I-Health-Chatbot
```

Your browser demo link will look like:

```text
https://YOUR-USERNAME.github.io/I-Health-Chatbot/
```

## Public References Used

- MedlinePlus Health Topics: https://medlineplus.gov/healthtopics.html
- MedlinePlus Web Service documentation: https://medlineplus.gov/about/developers/webservices/
- CDC Health Topics: https://www.cdc.gov/health-topics.html
- Mayo Clinic Diseases and Conditions: https://www.mayoclinic.org/diseases-conditions
- Mayo Clinic infectious disease overview: https://www.mayoclinic.org/diseases-conditions/infectious-diseases/symptoms-causes/syc-20351173
- NHS Health A to Z: https://www.nhs.uk/conditions/
- WHO fact sheets: https://www.who.int/news-room/fact-sheets
- American Heart Association heart attack warning signs: https://www.heart.org/en/health-topics/heart-attack/warning-signs-of-a-heart-attack
- OpenAI Responses API reference: https://platform.openai.com/docs/api-reference/responses/create
- OpenAI text generation guide: https://platform.openai.com/docs/guides/text-generation
