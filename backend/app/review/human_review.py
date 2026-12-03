import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import FindingStatus, Verdict
from app.models.finding import Finding, ReviewDecision
from app.models.user import User


def resolve_reviewer(db: Session, email: str | None) -> User | None:
    if not email:
        return None
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email, name=email.split("@")[0])
        db.add(user)
        db.flush()
    return user


def apply_decision(
    db: Session,
    finding: Finding,
    *,
    decision: str,
    note: str | None,
    modified_value: str | None,
    reviewer: User | None,
) -> ReviewDecision:
    record = ReviewDecision(
        finding_id=finding.id,
        reviewer_id=reviewer.id if reviewer else None,
        decision=decision,
        note=note,
        modified_value=modified_value,
    )
    db.add(record)

    finding.status = {
        "accept": FindingStatus.ACCEPTED.value,
        "reject": FindingStatus.REJECTED.value,
        "modify": FindingStatus.MODIFIED.value,
    }[decision]
    if modified_value:
        finding.detected = modified_value

    db.flush()
    return record


def recompute_verdict(db: Session, run_id: uuid.UUID) -> str:
    """Aggregate policy: a confirmed failure beats a pending review."""
    findings = list(db.scalars(select(Finding).where(Finding.analysis_run_id == run_id)))
    if not findings:
        return Verdict.NOT_APPLICABLE.value
    if any(f.status in (FindingStatus.OPEN.value, FindingStatus.ACCEPTED.value) for f in findings):
        return Verdict.FAIL.value
    if any(f.status == FindingStatus.NEEDS_REVIEW.value for f in findings):
        return Verdict.NEEDS_REVIEW.value
    return Verdict.PASS.value
