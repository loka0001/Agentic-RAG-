# Agentic RAG: post-surgery care prototype

[![ci](https://github.com/loka0001/Agentic-RAG-/actions/workflows/ci.yml/badge.svg)](https://github.com/loka0001/Agentic-RAG-/actions/workflows/ci.yml)

> This is the first prototype. The maintained version, with document-grounded retrieval, a deployed demo and much broader tests, is **[Medical-Agentic-RAG](https://github.com/loka0001/Medical-Agentic-RAG)**.

A multi-agent workflow that follows a patient after surgery. It structures the patient's report, rates the risk, and either delivers a recovery plan or holds it until a doctor reviews it.

![The care flow: patient input, interaction agent, mediator, doctor review for higher risk, then the patient mentor](docs/flow.png)

This is a research prototype. It is **not a medical device**, does not diagnose, and has no authentication. Do not enter real patient data.

## Flow

```mermaid
flowchart LR
  P[Patient report] --> I[InteractionAgent<br/>structure the data] --> M[MediatorAgent<br/>rate the risk]
  M -->|low| T[PatientMentorAgent<br/>track the plan]
  M -->|moderate or higher| D[Doctor review] --> T
  T -->|follow-up| M
```

- With `OPENAI_API_KEY` or `GITHUB_TOKEN` set, a model structures the report and reads follow-up messages. Without one, simple rules do.
- Risk is always rated by rules that match warning signs in English and Arabic. Despite the repository name, this prototype does **no document retrieval**.
- State is kept per patient in memory and is lost on restart.

## Run

Python 3.10 or later.

```bash
pip install -r requirements.txt
uvicorn api.app:app
```

Open `http://127.0.0.1:8000/docs`. A short cycle:

```bash
curl -X POST localhost:8000/api/patients/p1/report -H "Content-Type: application/json" \
  -d '{"patient_info": {"age": 61}, "surgery_protocol": "knee arthroscopy", "symptoms": "fever and redness"}'
# -> "status": "doctor_review_required"
curl -X POST localhost:8000/api/patients/p1/doctor-feedback -H "Content-Type: application/json" \
  -d '{"instructions": "Recheck tomorrow."}'
# -> "status": "plan_delivered"
```

`system_flow_ui.html` shows the flow as a page you can open in a browser.

## Test

```bash
pip install pytest httpx
pytest
```

The tests run the whole cycle offline with the rule-based path. The model-backed path is not tested automatically. CI runs the tests and a lint check.

## Authors

Built with Hazem Gamal and Maria Gamal; see the commit history.
