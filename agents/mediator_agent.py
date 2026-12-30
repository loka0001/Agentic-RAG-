"""
Rule-based triage. It matches warning signs in the reported symptoms.

This is a prototype: it does not retrieve documents. The maintained project,
Medical-Agentic-RAG, adds document retrieval and much broader rules.
"""

import re

from schemas.doctor_feedback import DoctorFeedback
from schemas.mediator_decision import MediatorDecision
from schemas.patient_feedback import PatientFeedback
from schemas.recovery_plan import RecoveryPlan, RecoveryPlanStep
from schemas.risk_level import RiskLevel
from schemas.structured_patient_data import StructuredPatientData

# Checked from the most severe level down.
WARNING_SIGNS = {
    RiskLevel.CRITICAL: [
        "heavy bleeding", "difficulty breathing", "cannot breathe", "can't breathe",
        "shortness of breath", "chest pain", "faint", "passed out", "seizure",
        "نزيف شديد", "صعوبة تنفس", "ألم في الصدر", "إغماء",
    ],
    RiskLevel.HIGH: ["pus", "foul smell", "wound opened", "severe pain", "calf pain", "صديد", "ألم شديد"],
    RiskLevel.MODERATE: ["fever", "redness", "swelling", "discharge", "vomiting", "حمى", "سخونية", "احمرار", "تورم"],
}
NEGATION = re.compile(r"(\b(no|not|without|denies)\b|لا يوجد|بدون)\s*$")

PLANS = {
    RiskLevel.LOW: [
        "Continue routine post-operative care.",
        "Take medications as prescribed.",
        "Keep the wound clean and dry.",
        "Contact your doctor if symptoms worsen.",
    ],
    RiskLevel.MODERATE: [
        "Wait for your doctor's review before changing your care.",
        "Monitor your symptoms closely.",
        "Do not take new medication unless it is prescribed.",
    ],
    RiskLevel.HIGH: [
        "Your doctor needs to review this soon.",
        "Seek urgent care if symptoms get worse.",
    ],
    RiskLevel.CRITICAL: ["Seek emergency medical care now. Do not wait for a reply here."],
}
RANK = list(RiskLevel)  # declared from LOW to CRITICAL


def screen(text: str) -> RiskLevel:
    text = text.lower()
    for level, signs in WARNING_SIGNS.items():
        for sign in signs:
            # Match at the start of a word, so "pus" does not match "campus".
            for match in re.finditer(r"(?<!\w)" + re.escape(sign), text):
                if not NEGATION.search(text[: match.start()]):
                    return level
    return RiskLevel.LOW


def plan_for(level: RiskLevel) -> RecoveryPlan:
    return RecoveryPlan(steps=[RecoveryPlanStep(step_number=i, instruction=t) for i, t in enumerate(PLANS[level], 1)])


def decision(level: RiskLevel, reasoning: str) -> MediatorDecision:
    return MediatorDecision(
        risk_level=level,
        reasoning=reasoning,
        recovery_plan=plan_for(level),
        requires_doctor_communication=level != RiskLevel.LOW,
    )


class MediatorAgent:
    """Rates the risk and proposes a recovery plan."""

    def process_structured_data(self, data: StructuredPatientData) -> MediatorDecision:
        parts = data.parsed_symptoms + data.images_descriptions + data.documents_descriptions
        level = screen(". ".join(parts))
        return decision(level, f"Rule-based screen of the reported symptoms: {level.value} risk.")

    def process_doctor_feedback(self, current: MediatorDecision, feedback: DoctorFeedback) -> MediatorDecision:
        plan = feedback.adjusted_recovery_plan or current.recovery_plan
        if feedback.instructions:
            step = RecoveryPlanStep(step_number=len(plan.steps) + 1, instruction=feedback.instructions)
            plan = RecoveryPlan(steps=[*plan.steps, step])
        return current.model_copy(update={"recovery_plan": plan, "requires_doctor_communication": False})

    def process_patient_feedback(self, current: MediatorDecision, feedback: PatientFeedback) -> MediatorDecision:
        text = ". ".join([feedback.notes_for_modification or "", *feedback.questions]).strip(". ")
        if not text:
            return current
        # Anything new goes back to the doctor, and risk never goes down on its own.
        level = max(screen(text), current.risk_level, RiskLevel.MODERATE, key=RANK.index)
        return decision(level, f"Patient update needs review: {text}")
