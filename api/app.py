import base64
import json
from typing import List, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from orchestrator import SystemOrchestrator
from schemas.doctor_feedback import DoctorFeedback
from schemas.mentor_state import MentorState
from schemas.patient_feedback import PatientFeedback
from schemas.patient_input import MediaItem, PatientInput
from schemas.recovery_plan import RecoveryPlan

app = FastAPI(
    title="Post-surgery care prototype",
    description="Triage, doctor review and follow-up. A prototype, not a medical device.",
    version="1.0.0"
)

orchestrator = SystemOrchestrator()
interaction_agent = orchestrator.interaction_agent
mentor_agent = orchestrator.mentor_agent


@app.post("/api/patients/{patient_id}/report", summary="Submit a patient report")
def submit_report(patient_id: str, report: PatientInput):
    return orchestrator.process_raw_input(patient_id, report)


@app.post("/api/patients/{patient_id}/doctor-feedback", summary="Doctor approves or edits a pending plan")
def doctor_feedback(patient_id: str, feedback: DoctorFeedback):
    return orchestrator.process_doctor_feedback(patient_id, feedback)


@app.post("/api/patients/{patient_id}/feedback", summary="Patient sends a follow-up")
def patient_feedback(patient_id: str, feedback: PatientFeedback):
    return orchestrator.process_patient_feedback(patient_id, feedback)

@app.post("/api/test-interaction-agent", summary="Test Interaction Agent")
async def test_interaction_agent(
    patient_data_json: str = Form(..., description="JSON string containing patient_info (dict), surgery_protocol (str), symptoms (str), and medications (str)"),
    images: Optional[List[UploadFile]] = File(None, description="Image files to upload"),
    image_descriptions: Optional[List[str]] = Form(None, description="Descriptions corresponding to each image"),
    documents: Optional[List[UploadFile]] = File(None, description="Document files (e.g. PDFs) to upload"),
    document_descriptions: Optional[List[str]] = Form(None, description="Descriptions corresponding to each document"),
):
    """
    Takes patient data (as JSON string) along with file uploads (images/documents),
    converts the files to base64, constructs the PatientInput schema, 
    runs it through the Interaction Agent, and returns the structured patient data.
    """
    try:
        # Parse the core patient data from JSON
        try:
            data = json.loads(patient_data_json)
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="Invalid JSON format in patient_data_json")

        # Process and convert images to base64
        media_images = []
        if images:
            img_descs = image_descriptions or []
            for i, img_file in enumerate(images):
                content = await img_file.read()
                b64_data = base64.b64encode(content).decode('utf-8')
                desc = img_descs[i] if i < len(img_descs) else img_file.filename
                media_images.append(MediaItem(file_data=b64_data, description=desc))

        # Process and convert documents to base64
        media_docs = []
        if documents:
            doc_descs = document_descriptions or []
            for i, doc_file in enumerate(documents):
                content = await doc_file.read()
                b64_data = base64.b64encode(content).decode('utf-8')
                desc = doc_descs[i] if i < len(doc_descs) else doc_file.filename
                media_docs.append(MediaItem(file_data=b64_data, description=desc))

        # Construct the PatientInput object expected by the agent
        patient_input = PatientInput(
            patient_info=data.get("patient_info", {}),
            surgery_protocol=data.get("surgery_protocol", ""),
            symptoms=data.get("symptoms"),
            medications=data.get("medications"),
            images=media_images if media_images else None,
            documents=media_docs if media_docs else None
        )
        
        # Run the agent
        structured_data = interaction_agent.process_raw_input(patient_input)
        
        return {"status": "success", "structured_data": structured_data}
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

@app.get("/", summary="Health check")
async def health_check():
    """Check if the API is running."""
    return {"status": "healthy"}

@app.post("/api/mentor/initialize", summary="Initialize Patient Recovery Plan")
async def initialize_mentor_plan(plan: RecoveryPlan):
    """
   Take the recovery plan, organize it, and initialize the state starting from the first step.

      """
    try:
  
        initial_state = mentor_agent.process_confirmed_plan(plan)
        return {"status": "success", "data": initial_state}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/mentor/update", summary="Process Patient Update")
async def process_patient_step_update(
    current_state: MentorState,
    patient_message: str = Form(..., description="Message from the patient about their condition")
):
    """
    Receives the current patient state and message to decide the next action:
    1. Advance to the next recovery step (returns MentorState).
    2. Request clarification or medical review (returns PatientFeedback).
    """

    try:
        result = mentor_agent.process_patient_update(current_state, patient_message)

        if isinstance(result, MentorState):
            return {
                "status": "success",
                "type": "state_updated",
                "message": "Patient moved to the next step.",
                "new_state": result
            }
        else:
            return {
                "status": "success",
                "type": "feedback_required",
                "message": "Action required: Question or Medical Review.",
                "feedback": result
            }

    except Exception as e:
        raise HTTPException(status_code=502, detail="The model call failed.") from e