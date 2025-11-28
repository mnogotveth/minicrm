from __future__ import annotations

from typing import List

from fastapi import Depends, FastAPI, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from . import models, schemas, services
from .database import Base, engine, get_db

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Mini CRM", version="0.1.0")


@app.post("/operators", response_model=schemas.OperatorRead, status_code=status.HTTP_201_CREATED)
def create_operator(payload: schemas.OperatorCreate, db: Session = Depends(get_db)) -> schemas.OperatorRead:
    operator = models.Operator(**payload.dict())
    db.add(operator)
    db.commit()
    db.refresh(operator)
    return operator


@app.get("/operators", response_model=List[schemas.OperatorRead])
def list_operators(db: Session = Depends(get_db)) -> List[schemas.OperatorRead]:
    return db.query(models.Operator).order_by(models.Operator.id).all()


@app.patch("/operators/{operator_id}", response_model=schemas.OperatorRead)
def update_operator(operator_id: int, payload: schemas.OperatorUpdate, db: Session = Depends(get_db)) -> schemas.OperatorRead:
    operator = db.get(models.Operator, operator_id)
    if not operator:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Operator not found")

    for field, value in payload.dict(exclude_unset=True).items():
        setattr(operator, field, value)
    db.commit()
    db.refresh(operator)
    return operator


@app.post("/sources", response_model=schemas.SourceRead, status_code=status.HTTP_201_CREATED)
def create_source(payload: schemas.SourceCreate, db: Session = Depends(get_db)) -> schemas.SourceRead:
    source = models.Source(**payload.dict())
    db.add(source)
    db.commit()
    db.refresh(source)
    return source


@app.get("/sources", response_model=List[schemas.SourceRead])
def list_sources(db: Session = Depends(get_db)) -> List[schemas.SourceRead]:
    sources = (
        db.query(models.Source)
        .options(joinedload(models.Source.operator_weights).joinedload(models.SourceOperatorWeight.operator))
        .order_by(models.Source.id)
        .all()
    )
    return sources


@app.put("/sources/{source_id}/weights", response_model=schemas.SourceRead)
def configure_source(source_id: int, payload: List[schemas.WeightAssignment], db: Session = Depends(get_db)) -> schemas.SourceRead:
    source = (
        db.query(models.Source)
        .options(joinedload(models.Source.operator_weights).joinedload(models.SourceOperatorWeight.operator))
        .filter(models.Source.id == source_id)
        .first()
    )
    if not source:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source not found")

    provided_ids = {assignment.operator_id for assignment in payload}
    existing = {weight.operator_id: weight for weight in list(source.operator_weights)}

    for assignment in payload:
        operator = db.get(models.Operator, assignment.operator_id)
        if not operator:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Operator {assignment.operator_id} not found",
            )
        weight = existing.get(assignment.operator_id)
        if weight:
            weight.weight = assignment.weight
        else:
            new_weight = models.SourceOperatorWeight(
                source_id=source.id,
                operator_id=operator.id,
                weight=assignment.weight,
            )
            db.add(new_weight)

    for operator_id, weight in existing.items():
        if operator_id not in provided_ids:
            db.delete(weight)

    db.commit()
    db.refresh(source)
    return source


@app.post("/leads", response_model=schemas.LeadRead, status_code=status.HTTP_201_CREATED)
def create_or_get_lead(payload: schemas.LeadCreate, db: Session = Depends(get_db)) -> schemas.LeadRead:
    lead = db.query(models.Lead).filter(models.Lead.external_id == payload.external_id).first()
    if lead:
        if payload.name and not lead.name:
            lead.name = payload.name
            db.commit()
            db.refresh(lead)
        return lead

    lead = models.Lead(external_id=payload.external_id, name=payload.name)
    db.add(lead)
    db.commit()
    db.refresh(lead)
    return lead


@app.get("/leads", response_model=List[schemas.LeadWithContacts])
def list_leads(db: Session = Depends(get_db)) -> List[schemas.LeadWithContacts]:
    leads = (
        db.query(models.Lead)
        .options(
            joinedload(models.Lead.contacts)
            .joinedload(models.Contact.source)
            .joinedload(models.Source.operator_weights)
            .joinedload(models.SourceOperatorWeight.operator),
            joinedload(models.Lead.contacts).joinedload(models.Contact.operator),
        )
        .order_by(models.Lead.id)
        .all()
    )
    return leads


@app.get("/contacts", response_model=List[schemas.ContactRead])
def list_contacts(db: Session = Depends(get_db)) -> List[schemas.ContactRead]:
    contacts = (
        db.query(models.Contact)
        .options(
            joinedload(models.Contact.lead),
            joinedload(models.Contact.source).joinedload(models.Source.operator_weights).joinedload(
                models.SourceOperatorWeight.operator
            ),
            joinedload(models.Contact.operator),
        )
        .order_by(models.Contact.id.desc())
        .all()
    )
    return contacts


@app.post("/contacts", response_model=schemas.ContactRead, status_code=status.HTTP_201_CREATED)
def create_contact(payload: schemas.ContactCreate, db: Session = Depends(get_db)) -> schemas.ContactRead:
    lead = db.query(models.Lead).filter(models.Lead.external_id == payload.lead_external_id).first()
    if not lead:
        lead = models.Lead(external_id=payload.lead_external_id, name=payload.lead_name)
        db.add(lead)
        db.flush()
    elif payload.lead_name and not lead.name:
        lead.name = payload.lead_name

    source = db.get(models.Source, payload.source_id)
    if not source:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source not found")

    operator = services.pick_operator_for_source(db, source.id)

    contact = models.Contact(
        lead_id=lead.id,
        source_id=source.id,
        operator_id=operator.id if operator else None,
        message=payload.message,
        extra_data=payload.extra_data,
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


@app.patch("/contacts/{contact_id}", response_model=schemas.ContactRead)
def update_contact(contact_id: int, payload: schemas.ContactUpdate, db: Session = Depends(get_db)) -> schemas.ContactRead:
    contact = (
        db.query(models.Contact)
        .options(joinedload(models.Contact.lead), joinedload(models.Contact.source), joinedload(models.Contact.operator))
        .filter(models.Contact.id == contact_id)
        .first()
    )
    if not contact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found")

    for field, value in payload.dict(exclude_unset=True).items():
        setattr(contact, field, value)
    db.commit()
    db.refresh(contact)
    return contact
