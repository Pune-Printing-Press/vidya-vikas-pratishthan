"""Question-bank logic that needs neither MongoDB nor the AI service."""

from __future__ import annotations

import random
import re
import unicodedata
from typing import Any, Dict, Iterable, List, Optional, Tuple

DIFFICULTIES = ("easy", "medium", "hard")
DIFFICULTY_LABELS = {"easy": "Easy", "medium": "Medium", "hard": "Difficult"}
DEFAULT_MARKS = {"easy": 1, "medium": 2, "hard": 4}
_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
_LEADING_NUMBER = re.compile(r"^\s*(?:q\.?\s*)?[\(\[]?(?:\d{1,3}|[ivx]{1,4}|[a-h])[\)\].:]\s+", re.IGNORECASE)


def subject_key(subject: str) -> str:
    return " ".join(subject.split()).casefold()


def clean_subject(subject: str) -> str:
    return " ".join(subject.split())


def text_key(text: str) -> str:
    """Normalised question text used to spot the same question in several sources."""
    text = unicodedata.normalize("NFC", text).translate(_DEVANAGARI_DIGITS)
    text = _LEADING_NUMBER.sub("", text)
    return re.sub(r"[\W_]+", "", text.casefold())


def lesson_number(value: str) -> str:
    return (value or "").translate(_DEVANAGARI_DIGITS).strip().rstrip(".")


def lesson_key(number: str, title: str) -> str:
    number = lesson_number(number)
    if number:
        return f"n:{number.casefold()}"
    return f"t:{' '.join((title or '').split()).casefold()}"


def _lesson_sort(number: str, first_seq: int) -> Tuple[int, Tuple[int, ...], int]:
    """Lesson "1.5" before "1.10" before "2"; lessons without a number go last."""
    parts = re.match(r"\d+(?:\.\d+)*", lesson_number(number))
    if parts:
        return (0, tuple(int(part) for part in parts.group().split(".")), first_seq)
    return (1, (), first_seq)


def dedupe(questions: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen = set()
    unique = []
    for question in questions:
        key = question.get("text_key") or text_key(question["text"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(question)
    return unique


def group_by_lesson(questions: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Group questions into lessons, ordered by lesson number then first appearance.

    Each lesson lists textbook questions, guide questions and previous-year paper questions (pyq).
    """
    lessons: Dict[str, Dict[str, Any]] = {}
    for question in sorted(questions, key=lambda q: q.get("seq", 0)):
        key = question.get("lesson_key") or lesson_key(question.get("lesson_number", ""), question.get("lesson_title", ""))
        lesson = lessons.get(key)
        if lesson is None:
            lesson = lessons[key] = {
                "lesson_number": question.get("lesson_number", ""),
                "lesson_title": question.get("lesson_title", "") or "Untitled lesson",
                "first_seq": question.get("seq", 0),
                "textbook": [],
                "guide": [],
                "pyq": [],
            }
        if question.get("source_type") == "question_paper":
            bucket = "pyq"
        else:
            bucket = "textbook" if question.get("origin") == "textbook" else "guide"
        lesson[bucket].append(public_question(question))

    ordered = sorted(lessons.values(), key=lambda l: _lesson_sort(l["lesson_number"], l["first_seq"]))
    for lesson in ordered:
        lesson.pop("first_seq")
    return ordered


def public_question(question: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": question["question_id"],
        "text": question["text"],
        "origin": question.get("origin", "textbook"),
        "question_type": question.get("question_type", "other"),
        "difficulty": question.get("difficulty", "medium"),
        "marks": question.get("marks", 0),
        "page": question.get("page"),
        "needs_figure": bool(question.get("needs_figure")),
        "lesson_number": question.get("lesson_number", ""),
        "lesson_title": question.get("lesson_title", ""),
    }


def for_papers(questions: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Questions a paper can use: not those that need a map or graph printed in the textbook."""
    return [question for question in questions if not question.get("needs_figure")]


def difficulty_counts(questions: Iterable[Dict[str, Any]]) -> Dict[str, int]:
    counts = {difficulty: 0 for difficulty in DIFFICULTIES}
    for question in questions:
        difficulty = question.get("difficulty")
        if difficulty in counts:
            counts[difficulty] += 1
    return counts


def select_questions(
    questions: List[Dict[str, Any]],
    wanted: Dict[str, int],
    rng: Optional[random.Random] = None,
) -> List[Dict[str, Any]]:
    """Pick the requested number of questions per difficulty at random.

    Raises ValueError naming every difficulty that does not have enough questions.
    """
    rng = rng or random.SystemRandom()
    pools = {difficulty: [] for difficulty in DIFFICULTIES}
    for question in questions:
        if question.get("difficulty") in pools:
            pools[question["difficulty"]].append(question)

    shortages = [
        f"{DIFFICULTY_LABELS[d]}: {wanted.get(d, 0)} requested, {len(pools[d])} available"
        for d in DIFFICULTIES
        if wanted.get(d, 0) > len(pools[d])
    ]
    if shortages:
        raise ValueError("Not enough questions in the bank. " + "; ".join(shortages) + ".")

    selected: List[Dict[str, Any]] = []
    for difficulty in DIFFICULTIES:
        selected.extend(rng.sample(pools[difficulty], wanted.get(difficulty, 0)))
    return selected


def marks_for(question: Dict[str, Any]) -> int:
    marks = question.get("marks") or 0
    return marks if marks > 0 else DEFAULT_MARKS.get(question.get("difficulty", "medium"), 2)


def _paper_question(question: Dict[str, Any], marks: int) -> Dict[str, Any]:
    return {
        "id": question["question_id"],
        "text": question["text"],
        "marks": max(1, int(marks)),
        "difficulty": question.get("difficulty", "medium"),
        "question_type": question.get("question_type", "other"),
        "lesson_title": question.get("lesson_title", ""),
    }


def simple_sections(selected: List[Dict[str, Any]], language: str = "en") -> List[Dict[str, Any]]:
    """Fallback layout without a model paper: one section per difficulty."""
    sections = []
    letters = iter(("विभाग अ", "विभाग ब", "विभाग क") if language == "mr" else ("Section A", "Section B", "Section C"))
    for difficulty in DIFFICULTIES:
        questions = [q for q in selected if q.get("difficulty") == difficulty]
        if not questions:
            continue
        sections.append(
            {
                "title": next(letters),
                "instructions": "खालील प्रश्नांची उत्तरे लिहा." if language == "mr" else "Answer the following questions.",
                "questions": [_paper_question(q, marks_for(q)) for q in questions],
            }
        )
    return sections


_SECTION_PREFIX = re.compile(r"^\s*(?:(?:q|que|प्र|प्रश्न)\s*\.?\s*[0-9०-९]{1,3}\s*[.):]?\s*)?(?:\(?[A-Fअ-ई]\)\s*)?", re.I)
_DEFAULT_TITLES = {
    "mcq": "Choose the correct alternative",
    "true_false": "State whether true or false",
    "fill_in_the_blank": "Fill in the blanks",
    "match_the_following": "Match the following",
    "one_word": "Answer in one word",
    "long_answer": "Answer the following in detail",
    "diagram": "Draw and label the diagrams",
    "map": "Answer the following map questions",
    "graph": "Answer the following graph questions",
    "numerical": "Solve the following",
}


def pattern_sections(selected: List[Dict[str, Any]], pattern: Dict[str, Any], language: str = "en") -> List[Dict[str, Any]]:
    """Lay out the selected questions like the model paper.

    Each question goes to the first section of the same question type that still has room,
    otherwise to the section whose marks per question are closest to the question's marks.
    Empty sections are dropped and the rest renumbered Q.1, Q.2, ...
    """
    slots = []
    for section in pattern.get("sections", []):
        slots.append(
            {
                "type": section.get("question_type") or "short_answer",
                "marks": int(section.get("marks_per_question") or 0),
                "room": max(1, int(section.get("question_count") or 1)),
                "title": section.get("title") or "",
                "instructions": section.get("instructions") or "",
                "questions": [],
            }
        )
    if not slots:
        return simple_sections(selected, language)

    leftover = []
    for question in selected:
        slot = next(
            (s for s in slots if s["type"] == question.get("question_type") and len(s["questions"]) < s["room"]),
            None,
        )
        if slot:
            slot["questions"].append(question)
        else:
            leftover.append(question)
    for question in leftover:
        wanted = marks_for(question)
        slot = min(slots, key=lambda s: (abs((s["marks"] or wanted) - wanted), len(s["questions"]) >= s["room"]))
        slot["questions"].append(question)

    prefix = "प्र." if language == "mr" else "Q."
    sections = []
    for slot in slots:
        if not slot["questions"]:
            continue
        title = _SECTION_PREFIX.sub("", slot["title"]).strip(" .:") or _DEFAULT_TITLES.get(slot["type"], "Answer the following")
        sections.append(
            {
                "title": f"{prefix}{len(sections) + 1} {title}",
                "instructions": slot["instructions"],
                "questions": [_paper_question(q, slot["marks"] or marks_for(q)) for q in slot["questions"]],
            }
        )
    return sections


def total_marks(sections: List[Dict[str, Any]]) -> int:
    return sum(q["marks"] for section in sections for q in section["questions"])


def apply_translation(paper: Dict[str, Any], translated: Dict[str, Any]) -> Dict[str, Any]:
    """Merge AI translations into a copy of the paper's layout; untranslated text stays as is."""
    texts = {}
    for section in translated.get("sections", []):
        for item in section.get("questions", []):
            if item.get("id") and item.get("text"):
                texts[item["id"]] = item["text"]

    translated_sections = translated.get("sections", [])
    sections = []
    for index, section in enumerate(paper["sections"]):
        source = translated_sections[index] if index < len(translated_sections) else {}
        sections.append(
            {
                "title": source.get("title") or section["title"],
                "instructions": source.get("instructions") or section.get("instructions", ""),
                "questions": [{**q, "text": texts.get(q["id"], q["text"])} for q in section["questions"]],
            }
        )
    return {
        "title": translated.get("title") or paper["title"],
        "general_instructions": translated.get("general_instructions") or paper.get("general_instructions", []),
        "sections": sections,
    }
