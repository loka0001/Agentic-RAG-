from typing import Optional

from pydantic import BaseModel

from schemas.recovery_plan import RecoveryPlan


class DoctorFeedback(BaseModel):
    """Input received from the doctor. An empty body approves the proposed plan."""

    instructions: Optional[str] = None
    adjusted_recovery_plan: Optional[RecoveryPlan] = None
    follow_up_required: bool = True
