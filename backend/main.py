from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Any, Dict, List, Literal, Optional
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.errors import PyMongoError

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from . import bank  # noqa: E402
from .lessons import LessonMatcher, lesson_ranges, lesson_texts  # noqa: E402
from .parser import parse_document  # noqa: E402

# The browser extracts page text (with OCR for scanned pages) and sends it in batches.
MAX_PAGES_PER_BATCH = 50
MAX_PAGE_CHARS = 60_000

Board = Literal["SSC", "CBSE"]
Language = Literal["en", "mr"]
SourceType = Literal["textbook", "guide", "question_paper"]
# Standard (class) of the books and papers. Everything uploaded before grades were recorded is
# Std 10, so a record without a grade counts as DEFAULT_GRADE.
DEFAULT_GRADE = 10
Grade = Annotated[int, Field(ge=1, le=12)]
GradeQuery = Annotated[int, Query(ge=1, le=12)]

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]
mongodb_uri = os.getenv("MONGODB_URI")
mongodb_database = os.getenv("MONGODB_DATABASE", "vidya_vikas_pratishthan")
mongo_client = MongoClient(mongodb_uri, serverSelectionTimeoutMS=5000) if mongodb_uri else None
_indexes_ready = False

app = FastAPI(title="Vidya Vikas Pratishthan API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["*"],
)


# --------------------------------------------------------------------------- helpers


def now() -> datetime:
    return datetime.now(timezone.utc)


def iso(value: Optional[datetime]) -> Optional[str]:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


def get_database():
    global _indexes_ready
    if mongo_client is None:
        raise HTTPException(status_code=503, detail="MONGODB_URI is not configured on the server.")
    database = mongo_client[mongodb_database]
    if not _indexes_ready:
        try:
            database["questions"].create_index([("board", ASCENDING), ("subject_key", ASCENDING), ("language", ASCENDING)])
            database["questions"].create_index("source_id")
            database["questions"].create_index("question_id")
            database["source_pages"].create_index([("source_id", ASCENDING), ("page", ASCENDING)], unique=True)
            database["sources"].create_index("source_id", unique=True)
            database["patterns"].create_index([("board", ASCENDING), ("subject_key", ASCENDING)])
            database["papers"].create_index("paper_id", unique=True)
            _indexes_ready = True
        except PyMongoError as error:
            raise HTTPException(status_code=503, detail="MongoDB is unavailable.") from error
    return database


def public_source(source: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "source_id": source["source_id"],
        "board": source["board"],
        "grade": grade_of(source),
        "subject": source["subject"],
        "language": source["language"],
        "source_type": source["source_type"],
        "file_name": source["file_name"],
        "total_pages": source["total_pages"],
        "pages_done": source.get("pages_done", 0),
        "status": source["status"],
        "question_count": source.get("question_count", 0),
        "model_paper_count": source.get("model_paper_count", 0),
        "created_at": iso(source.get("created_at")),
    }


def public_paper(paper: Dict[str, Any]) -> Dict[str, Any]:
    keys = (
        "paper_id", "board", "subject", "language", "title", "duration_minutes", "total_marks",
        "general_instructions", "sections", "counts", "pattern", "translations",
        "paper_type", "lessons", "medium_label", "bilingual", "pages",
    )
    result = {key: paper.get(key) for key in keys}
    result["translations"] = result["translations"] or {}
    result["grade"] = grade_of(paper)
    result["created_at"] = iso(paper.get("created_at"))
    return result


def grade_of(record: Dict[str, Any]) -> int:
    return int(record.get("grade") or DEFAULT_GRADE)


def grade_filter(grade: int) -> Dict[str, Any]:
    """Records of one standard; those saved before grades were recorded are Std 10."""
    return {"grade": {"$in": [grade, None]}} if grade == DEFAULT_GRADE else {"grade": grade}


def subject_filter(board: str, grade: int, subject: str, language: Optional[str] = None) -> Dict[str, Any]:
    query: Dict[str, Any] = {"board": board, **grade_filter(grade), "subject_key": bank.subject_key(subject)}
    if language:
        query["language"] = language
    return query


def load_bank(board: str, grade: int, subject: str, language: str) -> List[Dict[str, Any]]:
    try:
        questions = list(
            get_database()["questions"].find(subject_filter(board, grade, subject, language), {"_id": 0}).sort(
                [("created_at", ASCENDING), ("seq", ASCENDING)]
            )
        )
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Questions could not be loaded from MongoDB.") from error
    return bank.separate(questions)


def find_pattern(board: str, grade: int, subject: str, language: str) -> Optional[Dict[str, Any]]:
    subject_key = bank.subject_key(subject)
    if subject_key == "english" or subject_key.startswith("english ") or subject_key.endswith(" english"):
        return None
    try:
        patterns = list(
            get_database()["patterns"].find(subject_filter(board, grade, subject), {"_id": 0}).sort("created_at", DESCENDING)
        )
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Model papers could not be loaded from MongoDB.") from error
    patterns = [p for p in patterns if p.get("sections")]
    # The board paper printed in the subject's Navneet guide sets the format; then any other paper.
    patterns.sort(key=lambda p: (p.get("language") != language, p.get("source_type") != "guide", -len(p.get("sections", []))))
    return (patterns or [None])[0]


# --------------------------------------------------------------------------- health & catalogue


@app.get("/api/health")
def health_check() -> Dict[str, Any]:
    if mongo_client is None:
        raise HTTPException(status_code=503, detail="MONGODB_URI is not configured on the server.")
    try:
        mongo_client.admin.command("ping")
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="MongoDB is unavailable.") from error
    return {"status": "ok", "database": "connected"}


@app.get("/api/subjects")
def list_subjects(board: Board, grade: GradeQuery = DEFAULT_GRADE) -> Dict[str, Any]:
    try:
        sources = get_database()["sources"].find({"board": board, **grade_filter(grade)}, {"_id": 0, "subject": 1, "subject_key": 1})
        subjects: Dict[str, str] = {}
        for source in sources:
            subjects.setdefault(source["subject_key"], source["subject"])
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Subjects could not be loaded.") from error
    return {"board": board, "grade": grade, "subjects": sorted(subjects.values(), key=str.casefold)}


# --------------------------------------------------------------------------- sources (uploads)


class SourceCreate(BaseModel):
    board: Board
    grade: Grade = DEFAULT_GRADE
    subject: str = Field(min_length=1, max_length=80)
    language: Language
    source_type: SourceType
    file_name: str = Field(min_length=1, max_length=200)
    total_pages: int = Field(gt=0, le=2000)


@app.post("/api/sources")
def create_source(request: SourceCreate) -> Dict[str, Any]:
    subject = bank.clean_subject(request.subject)
    if not subject:
        raise HTTPException(status_code=400, detail="Enter a subject.")
    source = {
        "source_id": str(uuid4()),
        "board": request.board,
        "grade": request.grade,
        "subject": subject,
        "subject_key": bank.subject_key(subject),
        "language": request.language,
        "source_type": request.source_type,
        "file_name": Path(request.file_name).name,
        "total_pages": request.total_pages,
        "pages_done": 0,
        "status": "processing",
        "question_count": 0,
        "model_paper_count": 0,
        "created_at": now(),
    }
    try:
        get_database()["sources"].insert_one(dict(source))
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="The upload could not be saved to MongoDB.") from error
    return public_source(source)


def get_source(source_id: str) -> Dict[str, Any]:
    try:
        source = get_database()["sources"].find_one({"source_id": source_id}, {"_id": 0})
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="The upload could not be loaded.") from error
    if source is None:
        raise HTTPException(status_code=404, detail="Upload not found.")
    return source


class PageText(BaseModel):
    page: int = Field(gt=0, le=2000)
    text: str = Field(max_length=MAX_PAGE_CHARS)


class PageBatch(BaseModel):
    pages: List[PageText] = Field(min_length=1, max_length=MAX_PAGES_PER_BATCH)


@app.post("/api/sources/{source_id}/pages")
def save_pages(source_id: str, batch: PageBatch) -> Dict[str, Any]:
    """Store extracted page text. Sending a page again replaces it, so retries are safe."""
    source = get_source(source_id)
    if any(item.page > source["total_pages"] for item in batch.pages):
        raise HTTPException(status_code=400, detail="Page number is beyond the end of the PDF.")
    try:
        database = get_database()
        for item in batch.pages:
            database["source_pages"].update_one(
                {"source_id": source_id, "page": item.page},
                {"$set": {"text": item.text}},
                upsert=True,
            )
        pages_done = database["source_pages"].count_documents({"source_id": source_id})
        database["sources"].update_one({"source_id": source_id}, {"$set": {"pages_done": pages_done}})
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Page text could not be saved to MongoDB.") from error
    return {"pages_done": pages_done}


def page_lessons_from_english(source: Dict[str, Any], pages: List[Any]) -> Optional[Dict[int, Any]]:
    """For a Marathi textbook: each page's lesson, taken from the English edition of the same book.
    Balbharati's two editions have the same pages, and scanned Marathi headings are often unreadable."""
    if source["source_type"] != "textbook" or source["language"] == "en":
        return None
    database = get_database()
    english = database["sources"].find_one(
        {**subject_filter(source["board"], grade_of(source), source["subject"], "en"), "source_type": "textbook"}, {"_id": 0}
    )
    if not english or abs(int(english.get("total_pages") or 0) - int(source["total_pages"])) > 2:
        return None
    questions = list(
        database["questions"].find(
            {"source_id": english["source_id"]}, {"_id": 0, "lesson_number": 1, "lesson_title": 1, "page": 1, "seq": 1}
        )
    )
    # Lesson titles in the book's own language where its headings could be read.
    own_titles: Dict[str, str] = {}
    for item in parse_document(pages, source["source_type"], source["language"])["questions"]:
        own_titles.setdefault(item["lesson_number"], item["lesson_title"])
    mapping = {}
    for number, title, start, end in lesson_ranges(questions):
        for page in range(start, end + 1):
            mapping[page] = (number, own_titles.get(number) or title)
    return mapping or None


def guide_lessons_by_content(source: Dict[str, Any], pages: List[Any]) -> Optional[Dict[int, Any]]:
    """Each guide page's lesson, by comparing its text with the textbook's lessons."""
    database = get_database()
    lessons = []
    for textbook in database["sources"].find(
        {**subject_filter(source["board"], grade_of(source), source["subject"], source["language"]), "source_type": "textbook"},
        {"_id": 0, "source_id": 1},
    ):
        questions = list(
            database["questions"].find(
                {"source_id": textbook["source_id"]},
                {"_id": 0, "lesson_number": 1, "lesson_title": 1, "page": 1, "seq": 1, "text": 1},
            )
        )
        texts = {
            page["page"]: page["text"]
            for page in database["source_pages"].find({"source_id": textbook["source_id"]}, {"_id": 0, "page": 1, "text": 1})
        }
        lessons.extend(lesson_texts(questions, texts))
    if len(lessons) < 2:
        return None
    return LessonMatcher(lessons).page_lessons(sorted(pages)) or None


def textbook_lessons(source: Dict[str, Any]) -> Optional[Dict[str, str]]:
    """For a guide: the lessons of the subject's textbook (number -> title, in book order)."""
    if source["source_type"] != "guide":
        return None
    database = get_database()
    textbook_ids = [
        item["source_id"]
        for item in database["sources"].find(
            {**subject_filter(source["board"], grade_of(source), source["subject"], source["language"]), "source_type": "textbook"},
            {"_id": 0, "source_id": 1},
        )
    ]
    lessons: Dict[str, str] = {}
    for question in database["questions"].find(
        {"source_id": {"$in": textbook_ids}, "lesson_number": {"$ne": ""}},
        {"_id": 0, "lesson_number": 1, "lesson_title": 1, "seq": 1},
    ).sort("seq", ASCENDING):
        lessons.setdefault(question["lesson_number"], question["lesson_title"])
    return lessons or None


def assign_lessons(source: Dict[str, Any], parsed: Dict[str, Any]) -> None:
    """Puts question-paper questions under the textbook lesson whose text they match best."""
    database = get_database()
    lessons = []
    textbooks = database["sources"].find(
        {**subject_filter(source["board"], grade_of(source), source["subject"], source["language"]), "source_type": "textbook"},
        {"_id": 0, "source_id": 1},
    )
    for textbook in textbooks:
        questions = list(
            database["questions"].find(
                {"source_id": textbook["source_id"]},
                {"_id": 0, "lesson_number": 1, "lesson_title": 1, "page": 1, "seq": 1, "text": 1},
            )
        )
        pages = {
            page["page"]: page["text"]
            for page in database["source_pages"].find({"source_id": textbook["source_id"]}, {"_id": 0, "page": 1, "text": 1})
        }
        lessons.extend(lesson_texts(questions, pages))
    matcher = LessonMatcher(lessons) if lessons else None
    for item in parsed["questions"]:
        if item["lesson_number"]:
            continue
        found = matcher.match(item["text"]) if matcher else None
        if found:
            item["lesson_number"], item["lesson_title"] = found
        else:
            item["lesson_title"] = "Lesson not identified"


def build_question_records(source: Dict[str, Any], parsed: Dict[str, Any]) -> List[Dict[str, Any]]:
    created_at = now()
    records = []
    for index, item in enumerate(parsed["questions"]):
        number = bank.lesson_number(item["lesson_number"])
        records.append(
            {
                "question_id": str(uuid4()),
                "source_id": source["source_id"],
                "board": source["board"],
                "grade": grade_of(source),
                "subject": source["subject"],
                "subject_key": source["subject_key"],
                "language": source["language"],
                "source_type": source["source_type"],
                "origin": item["origin"],
                "lesson_number": number,
                "lesson_title": item["lesson_title"],
                "lesson_key": bank.lesson_key(number, item["lesson_title"]),
                "question_type": item["question_type"],
                "difficulty": item["difficulty"],
                "marks": item["marks"],
                "text": item["text"],
                "text_key": bank.text_key(item["text"]),
                "page": item["page"],
                "needs_figure": bool(item.get("needs_figure")),
                "answer": item.get("answer", ""),
                "seq": item["page"] * 1000 + index,
                "created_at": created_at,
            }
        )
    return records


@app.post("/api/sources/{source_id}/complete")
def complete_source(source_id: str) -> Dict[str, Any]:
    """Find lessons, questions and model papers in the stored page text (safe to call again)."""
    source = get_source(source_id)
    database = get_database()
    try:
        pages = [
            (page["page"], page["text"])
            for page in database["source_pages"].find({"source_id": source_id}, {"_id": 0, "page": 1, "text": 1})
        ]
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Page text could not be loaded.") from error
    if not pages:
        raise HTTPException(status_code=400, detail="No page text was received for this upload.")

    known_lessons = textbook_lessons(source)
    parsed = parse_document(
        pages, source["source_type"], source["language"], known_lessons, page_lessons_from_english(source, pages)
    )
    if source["source_type"] == "guide" and known_lessons:
        # A scanned guide whose chapter headings and contents can't be read: split it by matching
        # each page's content to the textbook's lessons, if that finds more of the book's lessons.
        by_content = guide_lessons_by_content(source, pages)
        if by_content:
            alternative = parse_document(pages, "guide", source["language"], known_lessons, by_content)

            def lessons_found(result: Dict[str, Any]) -> int:
                return len({q["lesson_number"] for q in result["questions"]} & set(known_lessons))

            if lessons_found(alternative) > lessons_found(parsed):
                parsed = alternative
    if source["source_type"] == "question_paper":
        try:
            assign_lessons(source, parsed)
        except PyMongoError as error:
            raise HTTPException(status_code=503, detail="Textbook lessons could not be loaded.") from error
    questions = build_question_records(source, parsed)
    patterns = [
        {
            "pattern_id": str(uuid4()),
            "source_id": source_id,
            "source_name": source["file_name"],
            "board": source["board"],
            "grade": grade_of(source),
            "subject": source["subject"],
            "subject_key": source["subject_key"],
            "language": source["language"],
            "source_type": source["source_type"],
            "created_at": now(),
            **paper,
            # An uploaded paper without its own heading is named after its file.
            "title": paper["title"] if paper["title"] != "Question paper" else Path(source["file_name"]).stem,
        }
        for paper in parsed["model_papers"]
    ]
    try:
        database["questions"].delete_many({"source_id": source_id})
        database["patterns"].delete_many({"source_id": source_id})
        if questions:
            database["questions"].insert_many(questions)
        if patterns:
            database["patterns"].insert_many(patterns)
        status = "ready" if len(pages) >= source["total_pages"] else "processing"
        database["sources"].update_one(
            {"source_id": source_id},
            {
                "$set": {
                    "status": status,
                    "pages_done": len(pages),
                    "question_count": len(questions),
                    "model_paper_count": len(patterns),
                }
            },
        )
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Extracted questions could not be saved to MongoDB.") from error
    return public_source(get_source(source_id))


@app.get("/api/sources")
def list_sources(board: Optional[Board] = None, subject: Optional[str] = None, grade: Optional[GradeQuery] = None) -> Dict[str, Any]:
    query: Dict[str, Any] = grade_filter(grade) if grade else {}
    if board:
        query["board"] = board
    if subject:
        query["subject_key"] = bank.subject_key(subject)
    try:
        sources = list(get_database()["sources"].find(query, {"_id": 0}).sort("created_at", DESCENDING).limit(200))
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Uploads could not be loaded.") from error
    return {"sources": [public_source(source) for source in sources]}


@app.delete("/api/sources/{source_id}")
def delete_source(source_id: str) -> Dict[str, Any]:
    get_source(source_id)
    try:
        database = get_database()
        removed = database["questions"].delete_many({"source_id": source_id}).deleted_count
        database["patterns"].delete_many({"source_id": source_id})
        database["source_pages"].delete_many({"source_id": source_id})
        database["sources"].delete_one({"source_id": source_id})
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="The upload could not be deleted.") from error
    return {"deleted": True, "questions_removed": removed}


@app.get("/api/sources/{source_id}/question-bank")
def source_question_bank(source_id: str) -> Dict[str, Any]:
    source = get_source(source_id)
    try:
        questions = list(get_database()["questions"].find({"source_id": source_id}, {"_id": 0}))
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Questions could not be loaded.") from error
    return {
        "source": public_source(source),
        "lessons": bank.group_by_lesson(questions),
        # A guide's reprints of the textbook exercises: not listed, only used for their answers.
        "reprinted": sum(1 for question in questions if bank.bank_part(question) == "reprint"),
    }


# --------------------------------------------------------------------------- subject question bank


@app.get("/api/question-bank")
def subject_question_bank(board: Board, subject: str, language: Language, grade: GradeQuery = DEFAULT_GRADE) -> Dict[str, Any]:
    questions = load_bank(board, grade, subject, language)
    pattern = find_pattern(board, grade, subject, language)
    return {
        "board": board,
        "grade": grade,
        "subject": subject,
        "language": language,
        # Papers can't print a textbook figure, so questions that need one are not counted as available.
        "counts": bank.difficulty_counts(bank.for_papers(questions)),
        "total": len(bank.for_papers(questions)),
        "needs_figure": len(questions) - len(bank.for_papers(questions)),
        "model_paper": {"title": pattern["title"], "source_name": pattern["source_name"]} if pattern else None,
        "lessons": bank.group_by_lesson(questions),
    }


PARITY_FIELDS = {
    "_id": 0, "subject": 1, "subject_key": 1, "language": 1, "source_type": 1, "origin": 1, "lesson_number": 1,
    "lesson_title": 1, "lesson_key": 1, "text_key": 1, "text": 1, "seq": 1, "created_at": 1,
}


@app.get("/api/medium-check")
def medium_check(board: Board, subject: Optional[str] = None, grade: GradeQuery = DEFAULT_GRADE) -> Dict[str, Any]:
    """The medium rule (see bank.medium_parity): every subject's English and Marathi editions of
    the same textbook or guide, compared lesson by lesson. Works for any board and subject."""
    source_query: Dict[str, Any] = {"board": board, **grade_filter(grade)}
    if subject:
        source_query["subject_key"] = bank.subject_key(subject)
    try:
        database = get_database()
        sources = list(database["sources"].find(source_query, {"_id": 0}).sort("created_at", ASCENDING))
        subjects: Dict[str, Dict[str, Any]] = {}
        for source in sources:
            if source["source_type"] not in bank.PARALLEL_PARTS or not bank.compares_mediums(source["subject"]):
                continue
            entry = subjects.setdefault(source["subject_key"], {"subject": source["subject"], "books": []})
            entry["books"].append(source)
        questions_by_subject: Dict[str, List[Dict[str, Any]]] = {key: [] for key in subjects}
        if subjects:
            cursor = database["questions"].find(
                {"board": board, **grade_filter(grade), "subject_key": {"$in": list(subjects)}, "source_type": {"$in": list(bank.PARALLEL_PARTS)}},
                PARITY_FIELDS,
            ).sort([("created_at", ASCENDING), ("seq", ASCENDING)])
            for question in cursor:
                questions_by_subject[question["subject_key"]].append(question)
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="The medium check could not be loaded from MongoDB.") from error

    report = []
    for key, entry in sorted(subjects.items(), key=lambda item: item[1]["subject"].casefold()):
        by_language: Dict[str, List[Dict[str, Any]]] = {}
        for question in questions_by_subject[key]:
            by_language.setdefault(question["language"], []).append(question)
        listed = [q for questions in by_language.values() for q in bank.separate(questions)]
        mediums: Dict[str, set] = {}
        for book in entry["books"]:
            mediums.setdefault(book["source_type"], set()).add(book["language"])
        parts = bank.medium_parity(listed, mediums)
        for part in parts:
            part["books"] = [public_source(book) for book in entry["books"] if book["source_type"] == part["part"]]
        report.append({"subject": entry["subject"], "parts": parts})
    return {"board": board, "grade": grade, "subjects": report}


class QuestionUpdate(BaseModel):
    text: Optional[str] = Field(None, min_length=1, max_length=5000)
    difficulty: Optional[Literal["easy", "medium", "hard"]] = None


@app.patch("/api/questions/{question_id}")
def update_question(question_id: str, request: QuestionUpdate) -> Dict[str, Any]:
    changes: Dict[str, Any] = {}
    if request.text is not None:
        text = request.text.strip()
        if not text:
            raise HTTPException(status_code=400, detail="Question text cannot be empty.")
        changes.update(text=text, text_key=bank.text_key(text))
    if request.difficulty is not None:
        changes["difficulty"] = request.difficulty
    if not changes:
        raise HTTPException(status_code=400, detail="Nothing to change.")
    try:
        collection = get_database()["questions"]
        result = collection.update_one({"question_id": question_id}, {"$set": changes})
        question = collection.find_one({"question_id": question_id}, {"_id": 0})
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="The question could not be updated.") from error
    if result.matched_count == 0 or question is None:
        raise HTTPException(status_code=404, detail="Question not found.")
    return bank.public_question(question)


@app.delete("/api/questions/{question_id}")
def delete_question(question_id: str) -> Dict[str, Any]:
    try:
        database = get_database()
        question = database["questions"].find_one({"question_id": question_id}, {"_id": 0, "source_id": 1})
        if question is None:
            raise HTTPException(status_code=404, detail="Question not found.")
        database["questions"].delete_one({"question_id": question_id})
        database["sources"].update_one({"source_id": question["source_id"]}, {"$inc": {"question_count": -1}})
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="The question could not be deleted.") from error
    return {"deleted": True}


# --------------------------------------------------------------------------- question papers


class PaperCreate(BaseModel):
    board: Board
    grade: Grade = DEFAULT_GRADE
    subject: str = Field(min_length=1, max_length=80)
    language: Language = "en"
    # With paper_type: the percentage of the marks for each difficulty. Without: question counts.
    easy: int = Field(0, ge=0, le=100)
    medium: int = Field(0, ge=0, le=100)
    hard: int = Field(0, ge=0, le=100)
    title: str = Field("", max_length=120)
    duration_minutes: int = Field(0, ge=0, le=600)
    paper_type: Optional[Literal["full_portion", "unit_test_1", "unit_test_2", "midterm", "class_test"]] = None
    lessons: List[str] = Field(default_factory=list, max_length=60)  # lesson numbers; ignored for full portion
    medium_label: str = Field("", max_length=40)  # shown on the paper, e.g. "Marathi / Semi"
    bilingual: bool = False  # also wanted in Marathi: the paper page adds the translation


@app.get("/api/paper-types")
def list_paper_types(subject: str = "") -> Dict[str, Any]:
    """Each paper type's marks and time for the subject (language subjects get more marks)."""
    return {
        "language_subject": bank.is_language_subject(subject),
        "paper_types": [bank.paper_spec(paper_type, subject) for paper_type in bank.PAPER_TYPES],
    }


@app.post("/api/papers")
def create_paper(request: PaperCreate) -> Dict[str, Any]:
    if request.paper_type:
        return create_typed_paper(request)
    wanted = {"easy": request.easy, "medium": request.medium, "hard": request.hard}
    if sum(wanted.values()) == 0:
        raise HTTPException(status_code=400, detail="Enter how many easy, medium and difficult questions you want.")
    if sum(wanted.values()) > 150:
        raise HTTPException(status_code=400, detail="A paper can have at most 150 questions.")

    questions = load_bank(request.board, request.grade, request.subject, request.language)
    if not questions:
        raise HTTPException(
            status_code=404,
            detail=f"No {request.board} {request.subject} questions are saved in this language yet. Upload a textbook or guide first.",
        )
    try:
        selected = bank.select_questions(bank.for_papers(questions), wanted)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    selected = [dict(question) for question in selected]
    attach_answers(selected, request.board, request.grade, request.subject, request.language)

    subject = questions[0]["subject"]
    marathi = request.language == "mr"
    title = request.title.strip() or f"{request.board} {subject} {'प्रश्नपत्रिका' if marathi else 'Question Paper'}"
    pattern = find_pattern(request.board, request.grade, subject, request.language)
    if pattern:
        sections = bank.pattern_sections(selected, pattern, request.language)
        general_instructions = pattern.get("general_instructions") or []
        duration = request.duration_minutes or pattern.get("duration_minutes") or 0
        note = None
    else:
        sections = (
            bank.language_sections(selected, request.language, subject)
            if bank.is_language_subject(subject) and (request.duration_minutes or 0) >= 180
            else bank.simple_sections(selected, request.language)
        )
        general_instructions = []
        duration = request.duration_minutes
        note = (
            "No model question paper is saved for this subject, so the Maharashtra 80-mark language-paper section format is used."
            if bank.is_language_subject(subject) and duration >= 180
            else "No model question paper is saved for this subject, so questions are grouped by difficulty."
        )
    general_instructions = general_instructions or (
        ["सर्व प्रश्न सोडवणे आवश्यक आहे.", "उजवीकडील अंक पूर्ण गुण दर्शवितात."]
        if marathi
        else ["All questions are compulsory.", "Figures to the right indicate full marks."]
    )

    paper = {
        "paper_id": str(uuid4()),
        "board": request.board,
        "grade": request.grade,
        "subject": subject,
        "subject_key": bank.subject_key(subject),
        "language": request.language,
        "title": title,
        "duration_minutes": duration or 180,
        "total_marks": bank.total_marks(sections),
        "general_instructions": general_instructions,
        "sections": sections,
        "counts": wanted,
        "pattern": {"title": pattern["title"], "source_name": pattern["source_name"]} if pattern else None,
        "translations": {},
        "created_at": now(),
    }
    try:
        get_database()["papers"].insert_one(dict(paper))
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="The question paper could not be saved.") from error
    return {**public_paper(paper), "note": note}


def attach_answers(selected: List[Dict[str, Any]], board: str, grade: int, subject: str, language: str) -> None:
    """Gives each selected question the answer printed in the subject's Navneet guide: its own
    answer for a guide question, otherwise the answer of the guide question it matches."""
    try:
        guide_answers = list(
            get_database()["questions"].find(
                {**subject_filter(board, grade, subject, language), "source_type": "guide", "answer": {"$nin": ["", None]}},
                {"_id": 0, "text": 1, "text_key": 1, "answer": 1, "lesson_number": 1},
            )
        )
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Answers could not be loaded.") from error
    matcher = bank.AnswerMatcher(guide_answers)
    for question in selected:
        question["answer"] = question.get("answer") or matcher.find(question)


def create_typed_paper(request: PaperCreate) -> Dict[str, Any]:
    """A paper of a given type: its marks and time come from the type, its questions from the chosen
    lessons (all lessons for a full portion test), split by difficulty by share of the marks."""
    percent = {"easy": request.easy, "medium": request.medium, "hard": request.hard}
    if sum(percent.values()) != 100:
        raise HTTPException(status_code=400, detail="The easy, medium and difficult percentages must add up to 100.")
    spec = bank.paper_spec(request.paper_type, request.subject)
    questions = bank.for_papers(load_bank(request.board, request.grade, request.subject, request.language))
    # Longer "questions" are nearly always OCR'd columns run together (a language paper's passage
    # question is allowed more); they stay in the bank (to be fixed there) but are left out of papers.
    longest = (900 if request.language == "mr" else 1200) if bank.is_language_subject(request.subject) else 500  # Devanagari lines are taller
    questions = [q for q in questions if len(q.get("text", "")) <= longest]
    if not questions:
        raise HTTPException(
            status_code=404,
            detail=f"No {request.board} {request.subject} questions are saved in this medium yet. Upload a textbook or guide first.",
        )
    if not spec["full_portion"]:
        if not request.lessons:
            raise HTTPException(status_code=400, detail="Choose the lessons this paper covers.")
        chosen = {bank.lesson_number(number) for number in request.lessons}
        questions = [q for q in questions if bank.lesson_number(q.get("lesson_number", "")) in chosen]
    include_reading_materials = bank.is_language_subject(request.subject) and spec["marks"] == 80
    pattern = find_pattern(request.board, request.grade, request.subject, request.language)
    reading_materials = pattern.get("reading_materials", []) if pattern else []
    question_marks = spec["marks"] - bank.LANGUAGE_CONTENT_MARKS if include_reading_materials else spec["marks"]
    # Answers first, so selection can prefer questions the Navneet guide answers.
    attach_answers(questions, request.board, request.grade, request.subject, request.language)
    try:
        selected = bank.select_by_marks(questions, question_marks, percent)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    subject = questions[0]["subject"] if questions else request.subject
    marathi = request.language == "mr"
    title = request.title.strip() or f"{request.board} {subject} {'प्रश्नपत्रिका' if marathi else 'Question Paper'}"
    if pattern:
        layout_pattern = bank.without_reading_sections(pattern) if include_reading_materials else pattern
        sections = bank.pattern_sections(selected, layout_pattern, request.language, keep_marks=True)
        if include_reading_materials:
            sections = bank.prepend_language_content(sections, request.language, reading_materials)
        general_instructions = pattern.get("general_instructions") or []
    else:
        sections = bank.language_sections(
            selected,
            request.language,
            subject,
            reading_materials if include_reading_materials else None,
        ) if spec["marks"] == 80 else bank.simple_sections(selected, request.language)
        general_instructions = []
    general_instructions = general_instructions or (
        ["सर्व प्रश्न सोडवणे आवश्यक आहे.", "उजवीकडील अंक पूर्ण गुण दर्शवितात."]
        if marathi
        else ["All questions are compulsory.", "Figures to the right indicate full marks."]
    )
    counts = {d: sum(1 for q in selected if q.get("difficulty") == d) for d in bank.DIFFICULTIES}
    lesson_titles = []
    for question in selected:
        name = question.get("lesson_title", "")
        if not spec["full_portion"] and name and name not in lesson_titles:
            lesson_titles.append(name)
    paper = {
        "paper_id": str(uuid4()),
        "board": request.board,
        "grade": request.grade,
        "subject": subject,
        "subject_key": bank.subject_key(subject),
        "language": request.language,
        "medium_label": request.medium_label.strip(),
        "bilingual": request.bilingual and request.language == "en",
        "title": title,
        "paper_type": {"id": spec["id"], "label": spec["label"]},
        "lessons": sorted({bank.lesson_number(n) for n in request.lessons}) if not spec["full_portion"] else [],
        "duration_minutes": spec["minutes"],
        "pages": spec["pages"],
        "total_marks": bank.total_marks(sections),
        "general_instructions": general_instructions,
        "sections": sections,
        "counts": counts,
        "pattern": {"title": pattern["title"], "source_name": pattern["source_name"]} if pattern else None,
        "translations": {},
        "created_at": now(),
    }
    try:
        get_database()["papers"].insert_one(dict(paper))
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="The question paper could not be saved.") from error
    return {**public_paper(paper), "note": None if pattern else "No model question paper is saved for this subject, so questions are grouped by difficulty."}


def get_paper(paper_id: str) -> Dict[str, Any]:
    try:
        paper = get_database()["papers"].find_one({"paper_id": paper_id}, {"_id": 0})
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="The question paper could not be loaded.") from error
    if paper is None:
        raise HTTPException(status_code=404, detail="Question paper not found.")
    return paper


@app.get("/api/papers")
def list_papers(board: Optional[Board] = None, subject: Optional[str] = None, grade: Optional[GradeQuery] = None) -> Dict[str, Any]:
    query: Dict[str, Any] = grade_filter(grade) if grade else {}
    if board:
        query["board"] = board
    if subject:
        query["subject_key"] = bank.subject_key(subject)
    try:
        papers = list(
            get_database()["papers"]
            .find(query, {"_id": 0, "paper_id": 1, "board": 1, "grade": 1, "subject": 1, "language": 1, "title": 1,
                          "total_marks": 1, "counts": 1, "created_at": 1, "translations": 1})
            .sort("created_at", DESCENDING)
            .limit(100)
        )
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Question papers could not be loaded.") from error
    return {
        "papers": [
            {
                **{k: paper.get(k) for k in ("paper_id", "board", "subject", "language", "title", "total_marks", "counts")},
                "grade": grade_of(paper),
                "has_marathi": paper.get("language") == "mr" or "mr" in (paper.get("translations") or {}),
                "created_at": iso(paper.get("created_at")),
            }
            for paper in papers
        ]
    }


@app.get("/api/papers/{paper_id}")
def read_paper(paper_id: str) -> Dict[str, Any]:
    return public_paper(get_paper(paper_id))


class TranslatedQuestion(BaseModel):
    id: str
    text: str = Field(max_length=5000)
    answer: str = Field("", max_length=100_000)  # answers have no length limit


class TranslatedSection(BaseModel):
    title: str = Field(max_length=300)
    instructions: str = Field("", max_length=1000)
    stimulus_title: str = Field("", max_length=300)
    stimulus: str = Field("", max_length=10_000)
    questions: List[TranslatedQuestion]


class Translation(BaseModel):
    title: str = Field(max_length=300)
    general_instructions: List[str] = []
    sections: List[TranslatedSection]


@app.put("/api/papers/{paper_id}/translations/mr")
def save_marathi_translation(paper_id: str, translation: Translation) -> Dict[str, Any]:
    """Store the Marathi version of a paper (translated in the browser)."""
    paper = get_paper(paper_id)
    if paper["language"] == "mr":
        raise HTTPException(status_code=400, detail="This question paper is already in Marathi.")
    marathi = bank.apply_translation(paper, translation.model_dump())
    try:
        get_database()["papers"].update_one({"paper_id": paper_id}, {"$set": {"translations.mr": marathi}})
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="The translation could not be saved.") from error
    paper.setdefault("translations", {})["mr"] = marathi
    return public_paper(paper)


@app.delete("/api/papers/{paper_id}")
def delete_paper(paper_id: str) -> Dict[str, Any]:
    get_paper(paper_id)
    try:
        get_database()["papers"].delete_one({"paper_id": paper_id})
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="The question paper could not be deleted.") from error
    return {"deleted": True}
