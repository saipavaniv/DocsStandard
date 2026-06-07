import shutil
import zipfile
import csv
from datetime import datetime
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import PROCESSED_DIR, TEMP_DIR, UPLOAD_DIR
from app.core.extractor import extract_text
from app.core.filename_generator import generate_filename
from app.core.metadata_parser import parse_metadata
from app.core.validator import validate_file, validate_file_size
from app.database import get_db
from app.models import Job

router = APIRouter(prefix="/files", tags=["Files"])


class RenameOptions(BaseModel):
    company_name: str | None = None
    document_type: str | None = None
    reference_id: str | None = None
    date: str | None = None
    title: str | None = None

    include_company: bool = True
    include_title: bool = False
    include_document_type: bool = True
    include_reference_id: bool = True
    include_date: bool = True

    short_mode: bool = True
    separator: str = "_"
    case: str = "original"
    max_length: int = 100


class FinalizeRequest(BaseModel):
    final_filename: str | None = None


class BulkProcessRequest(BaseModel):
    job_ids: list[int]


class BulkFinalizeRequest(BaseModel):
    job_ids: list[int]


class ZipDownloadRequest(BaseModel):
    job_ids: list[int]


def make_unique_filename(filename: str) -> str:
    target_path = PROCESSED_DIR / filename

    if not target_path.exists():
        return filename

    stem = target_path.stem
    suffix = target_path.suffix
    counter = 1

    while True:
        candidate = f"{stem}_V{counter}{suffix}"
        candidate_path = PROCESSED_DIR / candidate

        if not candidate_path.exists():
            return candidate

        counter += 1


def save_uploaded_file(file: UploadFile) -> dict:
    extension = validate_file(file)
    unique_name = f"{uuid4().hex}{extension}"
    stored_path = UPLOAD_DIR / unique_name

    file_size = 0

    with stored_path.open("wb") as buffer:
        while chunk := file.file.read(1024 * 1024):
            file_size += len(chunk)
            validate_file_size(file_size)
            buffer.write(chunk)

    return {
        "original_filename": file.filename,
        "stored_filename": unique_name,
        "file_type": extension.replace(".", ""),
        "file_size": file_size,
    }


def create_job_from_file(file: UploadFile, db: Session) -> dict:
    file_data = save_uploaded_file(file)

    job = Job(
        original_filename=file_data["original_filename"],
        stored_filename=file_data["stored_filename"],
        status="uploaded",
        confidence=0.0,
        file_type=file_data["file_type"],
        file_size=file_data["file_size"],
    )

    db.add(job)
    db.commit()
    db.refresh(job)

    return {
        "job_id": job.id,
        "original_filename": job.original_filename,
        "file_type": job.file_type,
        "file_size_bytes": job.file_size,
        "status": job.status,
    }


def process_job(job: Job, db: Session) -> dict:
    file_path = UPLOAD_DIR / job.stored_filename

    if not file_path.exists():
        job.status = "file_missing"
        db.commit()
        return {
            "job_id": job.id,
            "original_filename": job.original_filename,
            "status": job.status,
            "error": "Uploaded file not found.",
        }

    extracted_text = extract_text(file_path, job.file_type)

    if not extracted_text:
        job.status = "text_not_found"
        db.commit()
        return {
            "job_id": job.id,
            "original_filename": job.original_filename,
            "status": job.status,
            "message": "No readable text found. Manual override may be required.",
            "suggested_name": None,
        }

    metadata = parse_metadata(extracted_text)
    suggested_name = generate_filename(metadata, job.original_filename)

    job.status = "processed"
    job.suggested_name = suggested_name
    job.confidence = metadata["confidence"]

    db.commit()
    db.refresh(job)

    return {
        "job_id": job.id,
        "status": job.status,
        "original_filename": job.original_filename,
        "suggested_name": job.suggested_name,
        "confidence": job.confidence,
        "metadata": metadata,
        "text_preview": extracted_text[:400],
    }


def finalize_job(job: Job, db: Session, final_filename: str | None = None) -> dict:
    if job.status == "completed" and job.suggested_name:
        final_path = PROCESSED_DIR / job.suggested_name

        return {
            "job_id": job.id,
            "original_filename": job.original_filename,
            "final_filename": job.suggested_name,
            "status": job.status,
            "processed_path": str(final_path),
            "message": "File was already finalized.",
        }

    source_path = UPLOAD_DIR / job.stored_filename

    if not source_path.exists():
        job.status = "file_missing"
        db.commit()
        return {
            "job_id": job.id,
            "original_filename": job.original_filename,
            "status": job.status,
            "error": "Uploaded file not found.",
        }

    filename_to_use = final_filename or job.suggested_name

    if not filename_to_use:
        return {
            "job_id": job.id,
            "original_filename": job.original_filename,
            "status": "failed",
            "error": "No final filename available.",
        }

    if "/" in filename_to_use or "\\" in filename_to_use:
        return {
            "job_id": job.id,
            "original_filename": job.original_filename,
            "status": "failed",
            "error": "Invalid filename.",
        }

    unique_final_name = make_unique_filename(filename_to_use)
    final_path = PROCESSED_DIR / unique_final_name

    shutil.copy2(source_path, final_path)

    job.suggested_name = unique_final_name
    job.status = "completed"

    db.commit()
    db.refresh(job)

    return {
        "job_id": job.id,
        "original_filename": job.original_filename,
        "final_filename": job.suggested_name,
        "status": job.status,
        "processed_path": str(final_path),
    }


@router.post("/upload")
def upload_file(file: UploadFile = File(...), db: Session = Depends(get_db)):
    uploaded = create_job_from_file(file, db)
    return {"message": "File uploaded successfully.", **uploaded}


@router.post("/upload-bulk")
def upload_bulk(
    file1: UploadFile = File(...),
    file2: UploadFile | None = File(None),
    file3: UploadFile | None = File(None),
    file4: UploadFile | None = File(None),
    file5: UploadFile | None = File(None),
    db: Session = Depends(get_db),
):
    files = [file for file in [file1, file2, file3, file4, file5] if file is not None]

    uploaded = []
    failed = []

    for file in files:
        try:
            uploaded.append(create_job_from_file(file, db))
        except HTTPException as error:
            failed.append({"filename": file.filename, "error": error.detail})
        except Exception as error:
            failed.append({"filename": file.filename, "error": str(error)})

    return {
        "message": "Bulk upload completed.",
        "uploaded_count": len(uploaded),
        "failed_count": len(failed),
        "uploaded": uploaded,
        "failed": failed,
    }


@router.post("/process/{job_id}")
def process_file(job_id: int, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()

    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")

    return process_job(job, db)


@router.post("/process-bulk")
def process_bulk(request: BulkProcessRequest, db: Session = Depends(get_db)):
    results = []

    for job_id in request.job_ids:
        job = db.query(Job).filter(Job.id == job_id).first()

        if not job:
            results.append({"job_id": job_id, "status": "not_found", "error": "Job not found."})
            continue

        results.append(process_job(job, db))

    return {
        "message": "Bulk processing completed.",
        "processed_count": len(results),
        "results": results,
    }


@router.post("/rename-preview/{job_id}")
def rename_preview(job_id: int, options: RenameOptions, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()

    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")

    metadata = {
        "company_name": options.company_name or "UNKNOWN-COMPANY",
        "document_type": options.document_type or "UnknownDocument",
        "reference_id": options.reference_id or "UNKNOWN",
        "date": options.date or "UNKNOWN-DATE",
        "title": options.title or "UNKNOWN-TITLE",
    }

    naming_options = {
        "include_company": options.include_company,
        "include_title": options.include_title,
        "include_document_type": options.include_document_type,
        "include_reference_id": options.include_reference_id,
        "include_date": options.include_date,
        "short_mode": options.short_mode,
        "separator": options.separator,
        "case": options.case,
        "max_length": options.max_length,
    }

    suggested_name = generate_filename(
        metadata=metadata,
        original_filename=job.original_filename,
        options=naming_options,
    )

    job.suggested_name = suggested_name
    job.status = "preview_updated"

    db.commit()
    db.refresh(job)

    return {
        "job_id": job.id,
        "original_filename": job.original_filename,
        "suggested_name": job.suggested_name,
        "status": job.status,
        "metadata_used": metadata,
        "naming_options": naming_options,
    }


@router.post("/finalize/{job_id}")
def finalize_file(
    job_id: int,
    request: FinalizeRequest,
    db: Session = Depends(get_db),
):
    job = db.query(Job).filter(Job.id == job_id).first()

    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")

    result = finalize_job(job, db, request.final_filename)

    if result.get("status") == "failed":
        raise HTTPException(status_code=400, detail=result.get("error"))

    return {
        "message": "File finalized successfully.",
        **result,
    }


@router.post("/finalize-bulk")
def finalize_bulk(
    request: BulkFinalizeRequest,
    db: Session = Depends(get_db),
):
    results = []

    for job_id in request.job_ids:
        job = db.query(Job).filter(Job.id == job_id).first()

        if not job:
            results.append({"job_id": job_id, "status": "not_found", "error": "Job not found."})
            continue

        results.append(finalize_job(job, db))

    completed_count = len([item for item in results if item.get("status") == "completed"])

    return {
        "message": "Bulk finalize completed.",
        "completed_count": completed_count,
        "total_requested": len(request.job_ids),
        "results": results,
    }


@router.post("/download-zip")
def download_zip(
    request: ZipDownloadRequest,
    db: Session = Depends(get_db),
):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    zip_filename = f"DocuStandard_Renamed_Files_{timestamp}.zip"
    zip_path = TEMP_DIR / zip_filename

    added_files = []

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zip_file:
        for job_id in request.job_ids:
            job = db.query(Job).filter(Job.id == job_id).first()

            if not job or job.status != "completed" or not job.suggested_name:
                continue

            file_path = PROCESSED_DIR / job.suggested_name

            if file_path.exists():
                zip_file.write(file_path, arcname=job.suggested_name)
                added_files.append(job.suggested_name)

    if not added_files:
        raise HTTPException(status_code=400, detail="No completed files available for ZIP download.")

    return FileResponse(
        path=zip_path,
        filename=zip_filename,
        media_type="application/zip",
    )
@router.get("/audit-report")
def download_audit_report(db: Session = Depends(get_db)):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    audit_filename = f"DocuStandard_Audit_Report_{timestamp}.csv"
    audit_path = TEMP_DIR / audit_filename

    jobs = db.query(Job).order_by(Job.id.asc()).all()

    with audit_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.writer(csv_file)

        writer.writerow(
            [
                "Job ID",
                "Original Filename",
                "Final/Suggested Filename",
                "Status",
                "Confidence",
                "File Type",
                "File Size Bytes",
            ]
        )

        for job in jobs:
            writer.writerow(
                [
                    job.id,
                    job.original_filename,
                    job.suggested_name or "",
                    job.status,
                    job.confidence,
                    job.file_type,
                    job.file_size,
                ]
            )

    return FileResponse(
        path=audit_path,
        filename=audit_filename,
        media_type="text/csv",
    )