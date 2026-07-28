# I Health Chatbot Architecture

## Pipeline

1. Patient intake collects age, sex/gender context, duration, severity, and free-text symptoms.
2. NLP preprocessing normalizes synonyms, tokenizes text, applies simple stemming, and extracts symptom entities.
3. RAG retrieval scores the user symptoms against the local condition knowledge base in `knowledge-base.js`.
4. Emergency rules run alongside retrieval for cardiac, stroke, anaphylaxis, breathing, infection, and neurologic red flags.
5. LLM generation is optional. When `OPENAI_API_KEY` is set, `server.py` sends the retrieved context to the OpenAI Responses API and asks the model for a grounded educational triage response.
6. If no API key is configured, the backend returns a local RAG/NLP fallback answer using the same retrieved context.

## Files

- `index.html`: app layout and intake form.
- `styles.css`: responsive clinical dashboard styling.
- `app.js`: frontend chat flow, browser fallback retrieval, backend API calls, and response sanitization.
- `knowledge-base.js`: local medical condition library with symptoms, causes, treatments, red flags, and public source links.
- `server.py`: Python RAG/NLP/LLM backend using only the standard library.
- `README.md`: run, publish, and API key instructions.

## Safety Design

- The app uses educational triage language instead of definitive diagnosis.
- Emergency symptoms are elevated before ordinary suggestions.
- The LLM is instructed to use only retrieved context.
- The frontend sanitizes generated HTML before rendering it.
- The app keeps working without an API key through local RAG fallback.

## Resume Summary

Built a health triage chatbot using NLP preprocessing, retrieval augmented generation over a local medical knowledge base, and optional OpenAI LLM generation. Implemented emergency red-flag detection, patient-context personalization by age and sex/gender, source-grounded responses, and safe fallback behavior when no model API key is configured.
