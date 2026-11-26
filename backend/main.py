from __future__ import annotations

import os
from pathlib import Path
import random
import re
from io import BytesIO
from datetime import datetime, timezone
from typing import Dict, List
from uuid import uuid4
from xml.sax.saxutils import escape

from gridfs import GridFSBucket
from gridfs.errors import NoFile
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, Query, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, conint, constr
from pymongo import MongoClient
from pymongo.errors import PyMongoError
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFError, TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from .question_bank import extract_pdf_questions

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
ALLOWED_LANGUAGES = {"eng", "hin", "mar"}
ALLOWED_SOURCE_TYPES = {"textbook", "guide"}

mongodb_uri = os.getenv("MONGODB_URI")
mongodb_database = os.getenv("MONGODB_DATABASE", "vidya_vikas_pratishthan")
mongo_client = (
    MongoClient(mongodb_uri, serverSelectionTimeoutMS=2000) if mongodb_uri else None
)

app = FastAPI(title="Vidya Vikas Pratishthan API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


class QuestionPaperRequest(BaseModel):
    lesson: constr(strip_whitespace=True, min_length=1, max_length=120)
    title: constr(strip_whitespace=True, min_length=1, max_length=100) = (
        "Practice Question Paper"
    )
    question_count: conint(gt=0, le=100)
    marks_per_question: conint(gt=0, le=100) = 1
    duration_minutes: conint(gt=0, le=600) = 60


def get_database():
    if mongo_client is None:
        raise HTTPException(status_code=503, detail="MONGODB_URI is not configured")
    return mongo_client[mongodb_database]


def get_questions_collection():
    return get_database()["questions"]


@app.get("/api/health")
def health_check() -> Dict[str, str]:
    if mongo_client is None:
        raise HTTPException(status_code=503, detail="MONGODB_URI is not configured")

    try:
        mongo_client.admin.command("ping")
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="MongoDB is unavailable") from error

    return {"status": "ok", "database": "connected", "database_name": mongodb_database}


@app.post("/api/documents")
async def upload_document(
    file: UploadFile = File(...),
    lesson: str = Form(...),
    source_type: str = Form(...),
    language: str = Form("eng"),
) -> Dict[str, object]:
    lesson = lesson.strip()
    if not lesson or len(lesson) > 120:
        raise HTTPException(status_code=400, detail="Lesson must be 1–120 characters.")
    if source_type not in ALLOWED_SOURCE_TYPES:
        raise HTTPException(status_code=400, detail="Source type must be textbook or guide.")
    if language not in ALLOWED_LANGUAGES:
        raise HTTPException(status_code=400, detail="Unsupported OCR language.")
    if not file.filename or Path(file.filename).suffix.lower() != ".pdf":
        raise HTTPException(status_code=400, detail="Upload a PDF file.")

    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="PDF must be 20 MB or smaller.")
    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="The uploaded file is not a valid PDF.")

    try:
        extracted = extract_pdf_questions(content, language)
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    if not extracted:
        raise HTTPException(
            status_code=422,
            detail="No numbered exercise questions were detected. Try a clearer scan or check the PDF.",
        )

    source_id = str(uuid4())
    source_name = Path(file.filename).name
    documents = [
        {
            "source_id": source_id,
            "lesson": lesson,
            "lesson_key": lesson.casefold(),
            "source_type": source_type,
            "source_name": source_name,
            "page": question["page"],
            "text": question["text"],
        }
        for question in extracted
    ]

    database = get_database()
    pdf_bucket = GridFSBucket(database, bucket_name="source_pdfs")
    source_documents = database["source_documents"]
    question_records = database["questions"]
    pdf_id = None
    uploaded_at = datetime.now(timezone.utc)
    try:
        pdf_id = pdf_bucket.upload_from_stream(
            source_name,
            BytesIO(content),
            metadata={
                "source_id": source_id,
                "lesson": lesson,
                "source_type": source_type,
            },
        )
        question_records.insert_many(documents)
        source_documents.insert_one(
            {
                "source_id": source_id,
                "source_name": source_name,
                "lesson": lesson,
                "lesson_key": lesson.casefold(),
                "source_type": source_type,
                "question_count": len(documents),
                "uploaded_at": uploaded_at,
                "pdf_id": pdf_id,
            }
        )
    except PyMongoError as error:
        try:
            question_records.delete_many({"source_id": source_id})
            source_documents.delete_one({"source_id": source_id})
            if pdf_id is not None:
                pdf_bucket.delete(pdf_id)
        except PyMongoError as cleanup_error:
            raise HTTPException(
                status_code=503,
                detail="Upload storage failed and partial data cleanup was incomplete.",
            ) from cleanup_error
        raise HTTPException(
            status_code=503,
            detail="The PDF or its extracted questions could not be saved to MongoDB.",
        ) from error

    return {
        "source_id": source_id,
        "lesson": lesson,
        "source_type": source_type,
        "source_name": source_name,
        "question_count": len(documents),
        "uploaded_at": uploaded_at.isoformat(),
    }


@app.get("/api/documents")
def list_documents(
    limit: int = Query(20, ge=1, le=100),
    skip: int = Query(0, ge=0),
) -> Dict[str, object]:
    try:
        collection = get_database()["source_documents"]
        total = collection.count_documents({})
        documents = list(
            collection.find({}, {"_id": 0, "pdf_id": 0})
            .sort("uploaded_at", -1)
            .skip(skip)
            .limit(limit)
        )
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Upload history could not be loaded.") from error

    for document in documents:
        uploaded_at = document["uploaded_at"]
        if uploaded_at.tzinfo is None:
            uploaded_at = uploaded_at.replace(tzinfo=timezone.utc)
        document["uploaded_at"] = uploaded_at.isoformat()

    return {"documents": documents, "total": total, "limit": limit, "skip": skip}


@app.get("/api/documents/{source_id}/file")
def download_source_pdf(source_id: str) -> StreamingResponse:
    try:
        database = get_database()
        source = database["source_documents"].find_one({"source_id": source_id})
        if source is None:
            raise HTTPException(status_code=404, detail="Uploaded PDF was not found.")
        stream = GridFSBucket(database, bucket_name="source_pdfs").open_download_stream(
            source["pdf_id"]
        )
    except NoFile as error:
        raise HTTPException(status_code=404, detail="Stored PDF file was not found.") from error
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Stored PDF could not be loaded.") from error

    def file_chunks():
        try:
            while True:
                chunk = stream.read(1024 * 1024)
                if not chunk:
                    break
                yield chunk
        finally:
            stream.close()

    filename = re.sub(r"[^A-Za-z0-9._-]+", "-", source["source_name"]).strip("-")
    filename = filename or "source-document.pdf"
    return StreamingResponse(
        file_chunks(),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/api/questions")
def list_questions(lesson: str) -> Dict[str, object]:
    lesson = lesson.strip()
    if not lesson or len(lesson) > 120:
        raise HTTPException(status_code=400, detail="Lesson must be 1–120 characters.")

    try:
        questions: List[Dict[str, object]] = list(
            get_questions_collection()
            .find(
                {"lesson_key": lesson.casefold()},
                {"_id": 0},
            )
            .sort([("source_type", 1), ("source_name", 1), ("page", 1)])
            .limit(2000)
        )
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Questions could not be loaded from MongoDB.") from error

    return {"lesson": lesson, "questions": questions}


def get_pdf_font(content: str) -> str:
    if not any(ord(character) > 255 for character in content):
        return "Helvetica"

    font_candidates = [
        Path("C:/Windows/Fonts/Nirmala.ttc"),
        Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"),
    ]
    for font_path in font_candidates:
        if not font_path.is_file():
            continue
        font_name = "VvpQuestionPaperUnicode"
        if font_name not in pdfmetrics.getRegisteredFontNames():
            try:
                if font_path.suffix.lower() == ".ttc":
                    pdfmetrics.registerFont(
                        TTFont(font_name, str(font_path), subfontIndex=0)
                    )
                else:
                    pdfmetrics.registerFont(TTFont(font_name, str(font_path)))
            except (OSError, TTFError) as error:
                raise HTTPException(
                    status_code=503,
                    detail="The installed Unicode font could not be loaded for PDF generation.",
                ) from error
        return font_name

    raise HTTPException(
        status_code=503,
        detail=(
            "A Devanagari font is required for Hindi or Marathi question papers. "
            "Install Nirmala UI or Noto Sans Devanagari."
        ),
    )


@app.post("/api/question-papers")
def create_question_paper(request: QuestionPaperRequest) -> Response:
    try:
        questions = list(
            get_questions_collection()
            .find({"lesson_key": request.lesson.casefold()}, {"_id": 0})
            .limit(2000)
        )
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Questions could not be loaded from MongoDB.") from error

    if not questions:
        raise HTTPException(
            status_code=404,
            detail=f"No questions are saved for lesson '{request.lesson}'.",
        )
    if len(questions) < request.question_count:
        raise HTTPException(
            status_code=422,
            detail=(
                f"This lesson has {len(questions)} questions; "
                f"you requested {request.question_count}."
            ),
        )

    selected_questions = random.SystemRandom().sample(
        questions,
        request.question_count,
    )
    total_marks = request.question_count * request.marks_per_question
    paper_content = (
        request.title
        + request.lesson
        + "".join(str(question["text"]) for question in selected_questions)
    )
    font_name = get_pdf_font(paper_content)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "PaperTitle",
        parent=styles["Title"],
        fontName=font_name,
        textColor=colors.HexColor("#23408E"),
        alignment=TA_CENTER,
        fontSize=18,
        leading=24,
        spaceAfter=8,
    )
    meta_style = ParagraphStyle(
        "PaperMeta",
        parent=styles["Normal"],
        fontName=font_name,
        alignment=TA_CENTER,
        fontSize=10,
        leading=16,
        textColor=colors.HexColor("#475569"),
        spaceAfter=18,
    )
    question_style = ParagraphStyle(
        "PaperQuestion",
        parent=styles["Normal"],
        fontName=font_name,
        fontSize=11,
        leading=17,
        spaceAfter=6,
    )

    story = [
        Paragraph(escape(request.title), title_style),
        Paragraph(
            f"Lesson: {escape(request.lesson)}"
            f" &nbsp;&nbsp; | &nbsp;&nbsp; Duration: {request.duration_minutes} minutes"
            f" &nbsp;&nbsp; | &nbsp;&nbsp; Maximum marks: {total_marks}",
            meta_style,
        ),
        Paragraph(
            "<b>Instructions:</b> Answer all questions.",
            ParagraphStyle(
                "PaperInstructions",
                parent=styles["Normal"],
                fontName=font_name,
            ),
        ),
        Spacer(1, 8 * mm),
    ]
    for index, question in enumerate(selected_questions, start=1):
        question_text = escape(str(question["text"])).replace("\n", "<br/>")
        story.append(
            Paragraph(
                f"<b>{index}.</b> {question_text}"
                f"<br/><font color='#64748B'>[{request.marks_per_question} marks]</font>",
                question_style,
            )
        )
        story.append(Spacer(1, 5 * mm))

    output = BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=22 * mm,
        leftMargin=22 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        title=request.title,
        author="Vidya Vikas Pratishthan",
    )
    document.build(story)
    filename = re.sub(r"[^A-Za-z0-9_-]+", "-", request.title).strip("-")[:80]
    filename = filename or "question-paper"

    return Response(
        content=output.getvalue(),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}.pdf"'},
    )
