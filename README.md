# Agentic RAG: post-surgery care prototype

> This is the first prototype. The maintained version, with document-grounded RAG, tests, a deployed demo and full documentation, is **[Medical-Agentic-RAG](https://github.com/loka0001/Medical-Agentic-RAG)**.

A multi-agent workflow that follows a patient after surgery, built with LangChain and FastAPI. It turns raw patient input into structured data, rates the risk, and either sends a recovery plan to the patient or pauses for a doctor.

## Flow

```
patient input (text, images, documents)
        │
        ▼
 InteractionAgent ── structures symptoms, medications and protocol
        │
        ▼
 MediatorAgent ───── rates the risk
        │
        ├── low ───────────────► PatientMentorAgent ─ recovery guidance
        │
        └── moderate or higher ─► doctor review ─► confirmed plan ─► PatientMentorAgent
```

`orchestrator.py` keeps state between cycles: a pending decision waits for doctor feedback, and the last confirmed plan feeds the mentor agent. Typed Pydantic schemas live in `schemas/`.

## Run

```bash
pip install -r requirements.txt
echo "OPENAI_API_KEY=..." > .env
uvicorn api.app:app --reload
```

Open `http://127.0.0.1:8000/docs` to try the interaction agent with file uploads. `system_flow_ui.html` shows the flow in the browser.

This is a research prototype. It is not a medical device and does not diagnose.
