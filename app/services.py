from __future__ import annotations

import random
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from . import models


def _operator_active_load(db: Session, operator_id: int) -> int:
    return (
        db.query(func.count(models.Contact.id))
        .filter(models.Contact.operator_id == operator_id, models.Contact.is_active.is_(True))
        .scalar()
        or 0
    )


def pick_operator_for_source(db: Session, source_id: int) -> Optional[models.Operator]:
    assignments = (
        db.query(models.SourceOperatorWeight)
        .join(models.Operator)
        .filter(
            models.SourceOperatorWeight.source_id == source_id,
            models.Operator.is_active.is_(True),
        )
        .all()
    )

    candidates: list[tuple[models.Operator, int]] = []
    for assignment in assignments:
        operator = assignment.operator
        current_load = _operator_active_load(db, operator.id)
        if current_load >= operator.load_limit:
            continue
        if assignment.weight <= 0:
            continue
        candidates.append((operator, assignment.weight))

    if not candidates:
        return None

    operators, weights = zip(*candidates)
    return random.choices(list(operators), weights=weights, k=1)[0]
