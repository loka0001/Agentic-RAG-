from agents.interaction_agent import InteractionAgent
from agents.mediator_agent import MediatorAgent
from agents.patient_mentor_agent import PatientMentorAgent
from schemas.doctor_feedback import DoctorFeedback
from schemas.mediator_decision import MediatorDecision
from schemas.patient_feedback import PatientFeedback
from schemas.patient_input import PatientInput


class SystemOrchestrator:
    """
    Runs the care cycle. State is kept per patient, in memory.

    A decision that needs a doctor stays pending until the doctor answers;
    nothing is delivered to the patient before that.
    """

    def __init__(self):
        self.interaction_agent = InteractionAgent()
        self.mediator_agent = MediatorAgent()
        self.mentor_agent = PatientMentorAgent()
        self.pending: dict[str, MediatorDecision] = {}
        self.current: dict[str, MediatorDecision] = {}

    def process_raw_input(self, patient_id: str, raw_input: PatientInput):
        data = self.interaction_agent.process_raw_input(raw_input)
        return self._route(patient_id, self.mediator_agent.process_structured_data(data))

    def process_doctor_feedback(self, patient_id: str, feedback: DoctorFeedback):
        decision = self.pending.get(patient_id)
        if decision is None:
            return {"status": "error", "message": "No pending decision for this patient."}
        return self._deliver(patient_id, self.mediator_agent.process_doctor_feedback(decision, feedback))

    def process_patient_feedback(self, patient_id: str, feedback: PatientFeedback):
        decision = self.pending.get(patient_id) or self.current.get(patient_id)
        if decision is None:
            return {"status": "error", "message": "No earlier decision for this patient."}
        updated = self.mediator_agent.process_patient_feedback(decision, feedback)
        if updated is decision:
            return {"status": "unchanged", "decision": decision}
        return self._route(patient_id, updated)

    def _route(self, patient_id: str, decision: MediatorDecision):
        if decision.requires_doctor_communication:
            self.pending[patient_id] = decision
            return {"status": "doctor_review_required", "decision": decision}
        return self._deliver(patient_id, decision)

    def _deliver(self, patient_id: str, decision: MediatorDecision):
        self.pending.pop(patient_id, None)
        self.current[patient_id] = decision
        return {
            "status": "plan_delivered",
            "decision": decision,
            "mentor_state": self.mentor_agent.process_confirmed_plan(decision.recovery_plan),
        }
