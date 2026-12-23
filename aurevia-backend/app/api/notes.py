from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.db.database import get_db
from app.models.case import Case, ClinicalNote
from app.models.user import User
from app.schemas.case import (
    ClinicalNoteCreate,
    ClinicalNoteOut,
    ClinicalNotePage,
    ClinicalNoteUpdate,
)
from app.services.audit_service import record_audit_event

router = APIRouter(tags=["clinical-notes"])

# Police and citizens are explicitly excluded from clinical notes.
_CLINICAL_NOTE_ROLES = {"counselor", "doctor"}


def _assert_clinical_note_access(case_obj: Case, current_user: User) -> None:
    if current_user.role == "admin":
        return
    if current_user.role in _CLINICAL_NOTE_ROLES and case_obj.assigned_to == current_user.id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to access clinical notes for this case.",
    )


def _to_note_out(note: ClinicalNote) -> ClinicalNoteOut:
    author_name = (
        (note.author.display_name or note.author.email)
        if note.author
        else None
    )
    return ClinicalNoteOut(
        id=note.id,
        case_id=note.case_id,
        author_id=note.author_id,
        author_name=author_name,
        author_role=note.author.role if note.author else None,
        content=note.content,
        created_at=note.created_at,
        updated_at=note.updated_at,
    )


@router.get("/cases/{case_id}/notes", response_model=ClinicalNotePage)
def list_case_notes(
    case_id: str,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    case_obj = db.query(Case).filter(Case.id == case_id).first()
    if not case_obj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found.")
    _assert_clinical_note_access(case_obj, current_user)

    query = db.query(ClinicalNote).filter(ClinicalNote.case_id == case_obj.id)
    total = query.count()
    rows = (
        query.options(joinedload(ClinicalNote.author))
        .order_by(ClinicalNote.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return ClinicalNotePage(
        items=[_to_note_out(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/cases/{case_id}/notes",
    response_model=ClinicalNoteOut,
    status_code=status.HTTP_201_CREATED,
)
def create_case_note(
    case_id: str,
    payload: ClinicalNoteCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    case_obj = db.query(Case).filter(Case.id == case_id).first()
    if not case_obj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found.")
    _assert_clinical_note_access(case_obj, current_user)

    clean_content = payload.content.strip()
    if not clean_content:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Clinical note content cannot be empty.",
        )

    note = ClinicalNote(
        case_id=case_obj.id,
        author_id=current_user.id,
        content=clean_content,
    )
    db.add(note)
    db.flush()
    record_audit_event(
        db,
        actor_id=current_user.id,
        action="clinical_note.created",
        target_type="clinical_note",
        target_id=note.id,
        details={"case_id": case_obj.id, "author_role": current_user.role},
    )
    db.commit()
    db.refresh(note)
    note = (
        db.query(ClinicalNote)
        .options(joinedload(ClinicalNote.author))
        .filter(ClinicalNote.id == note.id)
        .first()
    )
    return _to_note_out(note)


@router.patch("/notes/{note_id}", response_model=ClinicalNoteOut)
def update_note(
    note_id: str,
    payload: ClinicalNoteUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    note = (
        db.query(ClinicalNote)
        .options(joinedload(ClinicalNote.case_ref), joinedload(ClinicalNote.author))
        .filter(ClinicalNote.id == note_id)
        .first()
    )
    if not note or not note.case_ref:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Clinical note not found.")

    _assert_clinical_note_access(note.case_ref, current_user)
    if current_user.role != "admin" and note.author_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the note author or an administrator can edit this note.",
        )

    clean_content = payload.content.strip()
    if not clean_content:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Clinical note content cannot be empty.",
        )

    note.content = clean_content
    record_audit_event(
        db,
        actor_id=current_user.id,
        action="clinical_note.updated",
        target_type="clinical_note",
        target_id=note.id,
        details={"case_id": note.case_id, "author_role": current_user.role},
    )
    db.commit()
    db.refresh(note)
    return _to_note_out(note)
