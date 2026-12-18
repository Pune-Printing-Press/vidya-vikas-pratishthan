"""Question-bank logic that needs neither MongoDB nor the AI service."""

from __future__ import annotations

import random
import re
import unicodedata
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .language_content import CONTENT_MARKS, paper_sections as language_content_sections

DIFFICULTIES = ("easy", "medium", "hard")
LANGUAGE_CONTENT_MARKS = CONTENT_MARKS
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


BANK_PARTS = ("textbook", "guide", "pyq")


def bank_part(question: Dict[str, Any]) -> str:
    """The list a question belongs to, by the book it was read from: "textbook" (the textbook's own
    exercises), "guide" (the guide's own questions and its board papers), "pyq" (uploaded question
    papers), or "reprint" (a textbook exercise printed again in the guide: kept only for its answer)."""
    source_type = question.get("source_type")
    if source_type == "question_paper":
        return "pyq"
    if source_type == "textbook":
        return "textbook"
    if source_type == "guide":
        return "reprint" if question.get("origin") == "textbook" else "guide"
    return "textbook" if question.get("origin") == "textbook" else "guide"  # records without a source type


def separate(questions: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The subject's textbook, guide and previous-year questions: each list strictly from its own
    books, so a question printed in both the textbook and the guide is in both lists. Duplicates are
    removed only within a list, and textbook exercises reprinted in the guide are left out."""
    seen = set()
    kept = []
    for question in questions:
        part = bank_part(question)
        key = (part, question.get("text_key") or text_key(question["text"]))
        if part == "reprint" or key in seen:
            continue
        seen.add(key)
        kept.append(question)
    return kept


def group_by_lesson(questions: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Group questions into lessons, ordered by lesson number then first appearance.

    Each lesson lists textbook questions, guide questions and previous-year paper questions (pyq),
    by the book each was read from (see bank_part); textbook exercises reprinted in the guide are left out.
    """
    lessons: Dict[str, Dict[str, Any]] = {}
    for question in sorted(questions, key=lambda q: q.get("seq", 0)):
        bucket = bank_part(question)
        if bucket == "reprint":
            continue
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
        if question.get("source_type") == "textbook" and not lesson.get("from_textbook"):
            # Show the textbook's lesson title: a guide's OCR'd heading may be garbled.
            lesson["lesson_title"] = question.get("lesson_title") or lesson["lesson_title"]
            lesson["from_textbook"] = True
        lesson[bucket].append(public_question(question))

    ordered = sorted(lessons.values(), key=lambda l: _lesson_sort(l["lesson_number"], l["first_seq"]))
    for lesson in ordered:
        lesson.pop("first_seq")
        lesson.pop("from_textbook", None)
    return ordered


# Rule: the English- and Marathi-medium editions of a book (same board, subject and kind of book)
# are translations of each other, so each lesson must give the same number of questions in every
# medium. Question papers differ from year to year and language subjects are different books, so
# neither is compared. A difference always means extraction went wrong in at least one edition.
# Second rule: lessons are numbered 1, 2, 3 ... without gaps, so a lesson number that is missing
# (in every medium, where the first rule can't see it) was lost or merged into its neighbour.
PARALLEL_PARTS = ("textbook", "guide")


def compares_mediums(subject: str) -> bool:
    """Whether a subject's books exist as translated editions (not a language subject)."""
    return not is_language_subject(subject)


def medium_parity(questions: Iterable[Dict[str, Any]], mediums: Dict[str, Iterable[str]]) -> List[Dict[str, Any]]:
    """Compare one subject's listed questions across mediums, lesson by lesson.

    `questions` are the subject's bank questions in every language, already separated per
    language (see separate); `mediums` maps each part to the languages that have a book of that
    kind uploaded. A part is compared only when at least two mediums have one; a lesson missing
    from one medium counts as 0 there, so a lesson the parser lost shows up as a mismatch.
    """
    questions = list(questions)
    result = []
    for part in PARALLEL_PARTS:
        languages = sorted(set(mediums.get(part, ())), key=lambda code: (code != "en", code))
        lessons: Dict[str, Dict[str, Any]] = {}
        for question in sorted(questions, key=lambda q: q.get("seq", 0)):
            language = question.get("language")
            if language not in languages or bank_part(question) != part:
                continue
            key = question.get("lesson_key") or lesson_key(question.get("lesson_number", ""), question.get("lesson_title", ""))
            lesson = lessons.setdefault(
                key,
                {
                    "lesson_number": lesson_number(question.get("lesson_number", "")),
                    "titles": {},
                    "counts": {code: 0 for code in languages},
                    "first_seq": question.get("seq", 0),
                },
            )
            lesson["titles"].setdefault(language, question.get("lesson_title", "") or "Untitled lesson")
            lesson["counts"][language] += 1

        ordered = sorted(lessons.values(), key=lambda l: _lesson_sort(l["lesson_number"], l["first_seq"]))
        compared = len(languages) >= 2
        for lesson in ordered:
            lesson.pop("first_seq")
            lesson["matched"] = not compared or len(set(lesson["counts"].values())) == 1
        totals = {code: sum(l["counts"][code] for l in ordered) for code in languages}
        mismatched = sum(1 for lesson in ordered if not lesson["matched"])
        whole = {int(l["lesson_number"]) for l in ordered if l["lesson_number"].isdigit()}
        missing = [str(n) for n in range(1, max(whole, default=0)) if n not in whole]
        result.append(
            {
                "part": part,
                "mediums": languages,
                "compared": compared,
                "totals": totals,
                "mismatched_lessons": mismatched,
                "missing_lessons": missing,
                "matched": compared and mismatched == 0 and not missing,
                "lessons": ordered,
            }
        )
    return result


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


# Paper types: tests on part of the syllabus are short, the midterm and full-portion tests long.
PAPER_TYPES = {
    "full_portion": ("Full portion test", "long"),
    "unit_test_1": ("Unit test 1", "short"),
    "unit_test_2": ("Unit test 2", "short"),
    "midterm": ("Midterm", "long"),
    "class_test": ("Class test", "short"),
}
PAPER_MARKS = {("short", False): 20, ("short", True): 40, ("long", False): 40, ("long", True): 80}
PAPER_MINUTES = {20: 60, 40: 120, 80: 180}
# Printed length: one A4 page per 10 marks, as in the board's practice exams (40-mark papers on
# 4 pages, 80-mark language papers on 8).
MARKS_PER_PAGE = 10
_LANGUAGE_SUBJECT = re.compile(
    r"english|marathi|hindi|sanskrit|urdu|gujarati|kannada|telugu|tamil|bengali|punjabi|french|german|"
    r"मराठी|हिंदी|हिन्दी|संस्कृत|इंग्रजी",
    re.IGNORECASE,
)


def is_language_subject(subject: str) -> bool:
    return bool(_LANGUAGE_SUBJECT.search(subject or ""))


def paper_spec(paper_type: str, subject: str) -> Dict[str, Any]:
    """Marks and time of a paper type: 20/40 marks for a short test, 40/80 for a long one (the
    larger figure for language subjects); 1 hour for 20 marks, 2 for 40, 3 for 80."""
    label, length = PAPER_TYPES[paper_type]
    marks = PAPER_MARKS[(length, is_language_subject(subject))]
    return {
        "id": paper_type,
        "label": label,
        "marks": marks,
        "minutes": PAPER_MINUTES[marks],
        "pages": max(1, marks // MARKS_PER_PAGE),
        "full_portion": paper_type == "full_portion",
    }


def _split(total: int, percent: Dict[str, int]) -> Dict[str, int]:
    """Splits `total` by percentages, rounding so the parts add up to the total."""
    exact = {d: total * max(0, percent.get(d, 0)) / 100 for d in DIFFICULTIES}
    parts = {d: int(value) for d, value in exact.items()}
    for d in sorted(DIFFICULTIES, key=lambda d: exact[d] - parts[d], reverse=True):
        if sum(parts.values()) >= total:
            break
        if exact[d] > 0:
            parts[d] += 1
    return parts


def select_by_marks(
    questions: List[Dict[str, Any]],
    total: int,
    percent: Dict[str, int],
    rng: Optional[random.Random] = None,
) -> List[Dict[str, Any]]:
    """Picks questions at random until they add up to exactly `total` marks, with each difficulty's
    share of the marks close to `percent`. Returns copies whose "marks" are the marks in the paper.

    Raises ValueError when the questions can't make up the marks.
    """
    rng = rng or random.SystemRandom()
    pools = {d: [q for q in questions if q.get("difficulty") == d] for d in DIFFICULTIES}
    for pool in pools.values():
        rng.shuffle(pool)
        # Questions with a guide answer first, so the answer key is as complete as possible.
        pool.sort(key=lambda q: not q.get("answer"))
    goals = _split(total, percent)
    selected: List[Dict[str, Any]] = []
    used = set()
    picked_words: List[set] = []

    def near_copy(question: Dict[str, Any]) -> bool:
        # The same question from the textbook and the guide, worded a little differently.
        words = _words(question.get("text", ""))
        return len(words) >= 4 and any(len(words & other) / len(words | other) >= 0.7 for other in picked_words)

    def take(candidates: List[Dict[str, Any]], budget: int) -> int:
        for question in candidates:
            if budget <= 0:
                break
            marks = marks_for(question)
            if question["question_id"] not in used and marks <= budget and not near_copy(question):
                used.add(question["question_id"])
                selected.append({**question, "marks": marks})
                picked_words.append(_words(question.get("text", "")))
                budget -= marks
        return budget

    left = sum(take(pools[d], goals[d]) for d in DIFFICULTIES)
    if left:
        # Fill what a difficulty couldn't, from any difficulty, nearest difficulty first.
        rest = [q for d in ("medium", "easy", "hard") for q in pools[d]]
        left = take(rest, left)
    if left:
        spare = [q for d in ("medium", "easy", "hard") for q in pools[d] if q["question_id"] not in used]
        if not spare:
            raise ValueError(
                f"Not enough questions for a {total}-mark paper in the chosen lessons "
                f"({total - left} marks found). Choose more lessons or another paper type."
            )
        selected.append({**spare[0], "marks": left})  # the last question carries the remaining marks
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
        "answer": question.get("answer", ""),
    }


class AnswerMatcher:
    """Finds a guide's answer for a question: the guide question with the same text, or failing
    that the most similar one (same lesson first), if similar enough."""

    def __init__(self, guide_questions: Iterable[Dict[str, Any]]):
        self.by_key: Dict[str, str] = {}
        self.entries: List[Tuple[set, str, str]] = []
        for item in guide_questions:
            key = item.get("text_key") or text_key(item["text"])
            self.by_key.setdefault(key, item["answer"])
            words = _words(item["text"])
            if len(words) >= 3:
                self.entries.append((words, item.get("lesson_number", ""), item["answer"]))

    def find(self, question: Dict[str, Any], minimum: float = 0.6) -> str:
        key = question.get("text_key") or text_key(question["text"])
        if key in self.by_key:
            return self.by_key[key]
        words = _words(question["text"])
        if len(words) < 3:
            return ""
        best, best_score, best_lesson_match = "", 0.0, False
        for entry_words, lesson, answer in self.entries:
            overlap = len(words & entry_words)
            if not overlap:
                continue
            score = overlap / len(words | entry_words)
            lesson_match = bool(lesson and lesson == question.get("lesson_number"))
            if (score, lesson_match) > (best_score, best_lesson_match):
                best, best_score, best_lesson_match = answer, score, lesson_match
        return best if best_score >= minimum else ""


def _words(text: str) -> set:
    return {word for word in re.findall(r"(?:[^\W\d_]|[\u0900-\u0963\u0971-\u097f]){2,}|\d+", text.casefold())}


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


def language_sections(
    selected: List[Dict[str, Any]],
    language: str = "en",
    subject: str = "",
    reading_materials: Optional[List[Dict[str, str]]] = None,
) -> List[Dict[str, Any]]:
    """Fallback layout for 80-mark language papers, based on Maharashtra board formats.

    English is laid out as four prose/poetry/writing/literary sections plus the
    separately numbered novel section used by the HSC English paper. Marathi
    and other language papers use their five/six broad board sections.
    """
    english = bool(re.search(r"english|इंग्रजी", subject or "", re.IGNORECASE))
    if english:
        names = [
            ("SECTION I: PROSE", "Reading for comprehension, language study, summary and mind mapping."),
            ("SECTION II: POETRY", "Poetry and appreciation."),
            ("SECTION III: WRITING SKILLS", "Attempt the activities as instructed."),
            ("SECTION IV: LITERARY GENRE - NOVEL", "Complete the activities as instructed."),
        ]
        if language == "mr":
            names = [
                ("विभाग I: गद्य", "बोध, भाषा अभ्यास, सारांश आणि मननचित्र."),
                ("विभाग II: कविता", "काव्यवाचन आणि आस्वाद."),
                ("विभाग III: लेखन कौशल्य", "सूचनांनुसार कृती पूर्ण करा."),
                ("विभाग IV: साहित्यप्रकार - कादंबरी", "सूचनांनुसार कृती पूर्ण करा."),
            ]
    else:
        names = [
            (("विभाग I: गद्य उतारा" if language == "mr" else "SECTION I: READING"),
             ("गद्य उताऱ्यावर आधारित कृती पूर्ण करा." if language == "mr" else "Complete the activities based on the passage.")),
            (("विभाग II: व्याकरण आणि भाषा" if language == "mr" else "SECTION II: LANGUAGE"),
             ("व्याकरण आणि भाषाभ्यास पूर्ण करा." if language == "mr" else "Complete the language and grammar activities.")),
            (("विभाग III: कविता" if language == "mr" else "SECTION III: POETRY"),
             ("काव्यवाचन आणि आस्वाद." if language == "mr" else "Complete the poetry activities.")),
            (("विभाग IV: निबंधलेखन" if language == "mr" else "SECTION IV: WRITING"),
             ("सूचनांनुसार लेखन कृती पूर्ण करा." if language == "mr" else "Complete the composition activities.")),
            (("विभाग V: पत्रलेखन" if language == "mr" else "SECTION V: LETTER / COMPOSITION"),
             ("सूचनांनुसार पत्र अथवा निबंध लिहा." if language == "mr" else "Write the letter or composition as instructed.")),
        ]

    content = language_content_sections(language, reading_materials) if reading_materials is not None else []
    if content:
        if english:
            names = [
                ("SECTION III: LANGUAGE STUDY", "Complete the language activities as instructed."),
                ("SECTION IV: TEXTUAL PASSAGES", "Read the given text and complete the activities."),
                ("SECTION V: WRITING SKILLS", "Attempt the activities as instructed."),
                ("SECTION VI: LITERARY GENRE", "Complete the literature activities as instructed."),
            ]
        elif language == "mr":
            names = [
                ("विभाग III: व्याकरण आणि भाषा", "व्याकरण व भाषेवरील कृती पूर्ण करा."),
                ("विभाग IV: लेखन", "सूचनांनुसार लेखन कृती पूर्ण करा."),
                ("विभाग V: साहित्यवाचन", "साहित्यवाचनावरील कृती पूर्ण करा."),
                ("विभाग VI: पत्रलेखन", "सूचनांनुसार पत्रलेखन करा."),
                ("विभाग VII: सर्जनशील लेखन", "सूचनांनुसार लेखन करा."),
            ]
        else:
            names = [
                ("SECTION III: LANGUAGE", "Complete the language activities."),
                ("SECTION IV: READING", "Complete the reading activities."),
                ("SECTION V: WRITING", "Complete the writing activities."),
            ]

    if not selected:
        return content
    parts = max(1, min(len(names), len(selected)))
    bucket_sizes = [len(selected) // parts + (1 if index < len(selected) % parts else 0) for index in range(parts)]
    sections = []
    offset = 0
    for index, (title, instructions) in enumerate(names[:parts]):
        size = bucket_sizes[index]
        questions = selected[offset:offset + size]
        offset += size
        sections.append({
            "title": title,
            "instructions": instructions,
            "questions": [_paper_question(q, marks_for(q)) for q in questions],
        })
    if offset < len(selected):
        sections[-1]["questions"].extend(
            [_paper_question(q, marks_for(q)) for q in selected[offset:]]
        )
    return [*content, *sections]


def prepend_language_content(
    sections: List[Dict[str, Any]],
    language: str,
    reading_materials: Optional[List[Dict[str, str]]] = None,
) -> List[Dict[str, Any]]:
    """Adds scored unseen-reading and poetry sections before an uploaded paper pattern."""
    content = language_content_sections(language, reading_materials)
    if not sections:
        return content
    for index, section in enumerate(sections, CONTENT_MARKS // 10 + 1):
        title = section["title"]
        match = re.match(r"^((?:Q\.?|Que\.?|प्र\.?|प्रश्न)\s*)[0-9०-९]+(.*)$", title, re.I)
        if match:
            prefix = "प्र." if language == "mr" else "Q."
            section["title"] = f"{prefix}{index}{match.group(2)}"
    return [*content, *sections]


def without_reading_sections(pattern: Dict[str, Any]) -> Dict[str, Any]:
    """Removes model-paper slots that are replaced by the generated passage and poem."""
    reading = re.compile(r"passage|poem|poetry|unseen|गद्यांश|उतारा|कविता", re.I)
    return {
        **pattern,
        "sections": [
            section
            for section in pattern.get("sections", [])
            if not reading.search(f"{section.get('title', '')} {section.get('instructions', '')}")
        ],
    }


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


def pattern_sections(
    selected: List[Dict[str, Any]], pattern: Dict[str, Any], language: str = "en", keep_marks: bool = False
) -> List[Dict[str, Any]]:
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
    overflow = []
    for question in leftover:
        wanted = marks_for(question)
        available = [s for s in slots if len(s["questions"]) < s["room"]]
        if not available:
            overflow.append(question)
            continue
        slot = min(available, key=lambda s: (abs((s["marks"] or wanted) - wanted), len(s["questions"])))
        slot["questions"].append(question)

    prefix = "प्र." if language == "mr" else "Q."
    sections = []
    for slot_index, slot in enumerate(slots):
        if not slot["questions"]:
            continue
        source_title = slot["title"].strip()
        if source_title:
            title = source_title
        else:
            title = f"{prefix}{slot_index + 1} {_DEFAULT_TITLES.get(slot['type'], 'Answer the following')}"
        sections.append(
            {
                "title": title,
                "instructions": slot["instructions"],
                # keep_marks: the paper's total is fixed, so each question keeps the marks it was picked with.
                "questions": [
                    _paper_question(q, marks_for(q) if keep_marks else (slot["marks"] or marks_for(q)))
                    for q in slot["questions"]
                ],
            }
        )
    if overflow:
        sections.append(
            {
                "title": "प्र. अधिक प्रश्न" if language == "mr" else "Additional questions",
                "instructions": "",
                "questions": [
                    _paper_question(question, marks_for(question) if keep_marks else marks_for(question))
                    for question in overflow
                ],
            }
        )
    return sections


def total_marks(sections: List[Dict[str, Any]]) -> int:
    return sum(q["marks"] for section in sections for q in section["questions"])


def apply_translation(paper: Dict[str, Any], translated: Dict[str, Any]) -> Dict[str, Any]:
    """Merge AI translations into a copy of the paper's layout; untranslated text stays as is."""
    texts, answers = {}, {}
    for section in translated.get("sections", []):
        for item in section.get("questions", []):
            if item.get("id") and item.get("text"):
                texts[item["id"]] = item["text"]
            if item.get("id") and item.get("answer"):
                answers[item["id"]] = item["answer"]

    translated_sections = translated.get("sections", [])
    sections = []
    for index, section in enumerate(paper["sections"]):
        source = translated_sections[index] if index < len(translated_sections) else {}
        sections.append(
            {
                "title": source.get("title") or section["title"],
                "instructions": source.get("instructions") or section.get("instructions", ""),
                "stimulus_title": source.get("stimulus_title") or section.get("stimulus_title", ""),
                "stimulus": source.get("stimulus") or section.get("stimulus", ""),
                "questions": [
                    {**q, "text": texts.get(q["id"], q["text"]), "answer": answers.get(q["id"], q.get("answer", ""))}
                    for q in section["questions"]
                ],
            }
        )
    return {
        "title": translated.get("title") or paper["title"],
        "general_instructions": translated.get("general_instructions") or paper.get("general_instructions", []),
        "sections": sections,
    }
