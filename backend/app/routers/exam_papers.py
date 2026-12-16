# app/routers/exam_papers.py
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, contains_eager
from typing import List

from app.db.session import get_db
from app.models.users import OrganizationMember
from app.models.exams import Exam, ExamPaper
from app.models.classroom import Classroom
from app.models.exams import Subject, ClassSubject,Term
from app.routers.auth import get_current_user
from app.schemas.exam_paper import (BulkExamPaperCreate, BulkExamPaperOut, ExamPaperCreate,
                                    ExamPaperDeletionOut, ExamPaperDeletionPreview, ExamPaperOut,
                                    ExamPaperUpdate)
from app.dependencies import get_active_session
from app.services.exam_editing import lock_exam_record, require_editable
from app.services.bulk_exam_papers import create_bulk_exam_papers
from app.services.exam_paper_management import delete_paper_with_results, deletion_preview
from app.services.staff_permissions import require_teacher_class, teacher_class_scope

router = APIRouter(prefix="/exam-papers", tags=["Exam Papers"])


@router.post("/bulk", response_model=BulkExamPaperOut)
def bulk_create_exam_papers(
    request: BulkExamPaperCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
    active_session=Depends(get_active_session),
):
    return create_bulk_exam_papers(db, current_user, request, active_session)

# -------------------------
# GET all exam papers for org
# -------------------------
@router.get("", response_model=List[ExamPaperOut])
def get_exam_papers(
    db: Session = Depends(get_db),
    current_user: OrganizationMember = Depends(get_current_user),
    active_session=Depends(get_active_session)
):
    query = (
        db.query(ExamPaper)
        .join(Exam)
        .join(Classroom)
        .join(Subject)
        .join(Term)
        .options(
            contains_eager(ExamPaper.exam),
            contains_eager(ExamPaper.classroom).joinedload(Classroom.grade),
            contains_eager(ExamPaper.subject),
        )
        .filter(Exam.organization_id == current_user.org_id,
                Term.academic_year_id==active_session.id)
    )
    if current_user.org_role == "teacher":
        query = query.filter(Classroom.organization_id == current_user.org_id, teacher_class_scope(current_user))
    papers = query.all()

    result = []
    for p in papers:
        result.append(
            ExamPaperOut(
                id=p.id,
                exam_id=p.exam_id,
                classroom_id=p.classroom_id,
                subject_id=p.subject_id,
                total_marks=p.total_marks,
                pass_marks=p.pass_marks,
                exam_name=p.exam.name,
                classroom_name=f"{p.classroom.grade.name} {p.classroom.section}",
                subject_name=p.subject.name,
            )
        )

    return result

# -------------------------
# GET exam paper by ID
# -------------------------
@router.get("/{paper_id}", response_model=ExamPaperOut)
def get_exam_paper(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: OrganizationMember = Depends(get_current_user)
):
    paper = db.query(ExamPaper).join(Exam).filter(
        ExamPaper.id == paper_id,
        Exam.organization_id == current_user.org_id
    ).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Exam paper not found")
    require_teacher_class(db, current_user, paper.classroom_id)
    return paper

# -------------------------
# CREATE exam paper
# -------------------------
@router.post("", response_model=ExamPaperOut, status_code=status.HTTP_201_CREATED)
def create_exam_paper(
    paper_in: ExamPaperCreate,
    db: Session = Depends(get_db),
    current_user: OrganizationMember = Depends(get_current_user),
    active_session=Depends(get_active_session)
):
    require_editable(lock_exam_record(db, current_user.org_id, paper_in.exam_id))
    # Check if exam exists and belongs to org
    exam = (
        db.query(Exam).join(Term)
        .filter(
        Exam.id == paper_in.exam_id,
        Exam.organization_id == current_user.org_id,
        Term.academic_year_id==active_session.id
    ).first())
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")

    # Check if classroom exists and belongs to org
    classroom = db.query(Classroom).filter(
        Classroom.id == paper_in.classroom_id,
        Classroom.organization_id == current_user.org_id
    ).first()
    if not classroom:
        raise HTTPException(status_code=404, detail="Classroom not found")

    # Check if subject exists
    subject = db.query(Subject).filter(
        Subject.id == paper_in.subject_id,
        Subject.organization_id == current_user.org_id
    ).first()
    if not subject:
        raise HTTPException(status_code=404, detail="Subject not found")
    class_subject = db.query(ClassSubject).filter(
        ClassSubject.classroom_id == paper_in.classroom_id,
        ClassSubject.subject_id == paper_in.subject_id
    ).first()

    if not class_subject:
        raise HTTPException(
            status_code=400,
            detail="Subject is not assigned to this classroom"
        )

    # Prevent duplicate exam paper for same exam+classroom+subject
    existing = db.query(ExamPaper).filter(
        ExamPaper.exam_id == paper_in.exam_id,
        ExamPaper.classroom_id == paper_in.classroom_id,
        ExamPaper.subject_id == paper_in.subject_id
    ).first()
    if existing:
        raise HTTPException(
            status_code=400,
            detail="Exam paper already exists for this exam, class, and subject"
        )

    paper = ExamPaper(
        exam_id=paper_in.exam_id,
        classroom_id=paper_in.classroom_id,
        subject_id=paper_in.subject_id,
        total_marks=paper_in.total_marks,
        pass_marks=paper_in.pass_marks
    )
    db.add(paper)
    db.commit()
    db.refresh(paper)
    return {
    "id": paper.id,
    "exam_id": paper.exam_id,
    "classroom_id": paper.classroom_id,
    "subject_id": paper.subject_id,
    "total_marks": paper.total_marks,
    "pass_marks": paper.pass_marks,
    "exam_name": exam.name,
    "classroom_name": f"{classroom.grade.name} {classroom.section}",
    "subject_name": subject.name
}

# -------------------------
# UPDATE exam paper
# -------------------------
@router.put("/{paper_id}", response_model=ExamPaperOut)
def update_exam_paper(
    paper_id: int,
    paper_in: ExamPaperUpdate,
    db: Session = Depends(get_db),
    current_user: OrganizationMember = Depends(get_current_user)
):
    paper = db.query(ExamPaper).join(Exam).filter(
        ExamPaper.id == paper_id,
        Exam.organization_id == current_user.org_id
    ).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Exam paper not found")
    require_editable(lock_exam_record(db, current_user.org_id, paper.exam_id))
    db.refresh(paper)

    total = paper_in.total_marks if paper_in.total_marks is not None else paper.total_marks
    passing = paper_in.pass_marks if paper_in.pass_marks is not None else paper.pass_marks
    if total is None or passing is None or total <= 0 or not 0 <= passing <= total:
        raise HTTPException(422, "Marks must satisfy total > 0 and 0 <= pass marks <= total")

    if paper_in.total_marks is not None:
        paper.total_marks = paper_in.total_marks
    if paper_in.pass_marks is not None:
        paper.pass_marks = paper_in.pass_marks

    db.commit()
    db.refresh(paper)
    return paper

# -------------------------
# DELETE exam paper
# -------------------------
@router.get("/{paper_id}/deletion-preview", response_model=ExamPaperDeletionPreview)
def get_exam_paper_deletion_preview(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: OrganizationMember = Depends(get_current_user),
    active_session=Depends(get_active_session),
):
    return deletion_preview(db, current_user, active_session, paper_id)


@router.delete("/{paper_id}", response_model=ExamPaperDeletionOut)
def delete_exam_paper(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: OrganizationMember = Depends(get_current_user),
    active_session=Depends(get_active_session),
):
    return delete_paper_with_results(db, current_user, active_session, paper_id)
