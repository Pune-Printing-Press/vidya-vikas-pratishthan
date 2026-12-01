"""Finds the textbook lesson a question belongs to (for question papers, which have no lessons)."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

_STOPWORDS = set(
    """the a an and or of to in on for with by from at as is are was were be been being this that these those it its
    which what why how when where who whom whose following give write answer questions question complete choose
    correct option options alternative statement statements sentence sentences any two three four one five find
    explain state name your their there than then into about also not but can will would should may each other
    such have has had do does did all more most very use using given below above show draw activity activities
    marks reasons reason short brief detail""".split()
)


def tokens(text: str) -> List[str]:
    # Devanagari vowel signs and halant are not "word" characters to `\w`: include them explicitly.
    words = re.findall(r"(?:[^\W\d_]|[ऀ-ॣॱ-ॿ]){3,}", text.casefold())
    return [word for word in words if word not in _STOPWORDS]


class LessonMatcher:
    """TF-IDF similarity between a question and the text of each textbook lesson."""

    def __init__(self, lessons: List[Tuple[str, str, str]]):
        # lessons: (lesson_number, lesson_title, lesson text)
        self.lessons = [(number, title) for number, title, _ in lessons]
        counts = [Counter(tokens(f"{title} {title} {text}")) for _, title, text in lessons]
        documents = len(counts)
        frequency = Counter(word for count in counts for word in count)
        self.idf = {word: math.log((1 + documents) / (1 + n)) + 1 for word, n in frequency.items()}
        self.vectors = []
        for count in counts:
            vector = {word: (1 + math.log(n)) * self.idf[word] for word, n in count.items()}
            norm = math.sqrt(sum(value * value for value in vector.values())) or 1.0
            self.vectors.append({word: value / norm for word, value in vector.items()})

    def scores(self, text: str) -> List[float]:
        """Similarity of the text to each lesson, in lesson order."""
        words = Counter(word for word in tokens(text) if word in self.idf)
        if not words or not self.vectors:
            return [0.0] * len(self.vectors)
        query = {word: (1 + math.log(n)) * self.idf[word] for word, n in words.items()}
        norm = math.sqrt(sum(value * value for value in query.values())) or 1.0
        return [sum(vector.get(word, 0.0) * value for word, value in query.items()) / norm for vector in self.vectors]

    def match(self, text: str, minimum: float = 0.04) -> Optional[Tuple[str, str]]:
        scores = self.scores(text)
        if not scores:
            return None
        best = max(range(len(scores)), key=scores.__getitem__)
        return self.lessons[best] if scores[best] >= minimum else None

    def page_lessons(self, pages: List[Tuple[int, str]]) -> Dict[int, Tuple[str, str]]:
        """Each page's lesson by its content, for a book whose headings can't be read. Lessons run
        in book order, so the assignment is the best-scoring sequence that never goes back a lesson."""
        if len(self.lessons) < 2 or not pages:
            return {}
        table = [self.scores(text) for _, text in pages]
        count = len(self.lessons)
        best = [table[0][:]]  # best[i][l]: best total for pages 0..i with page i in lesson l
        back: List[List[int]] = [[0] * count]
        for row in table[1:]:
            previous = best[-1]
            running, running_at = float("-inf"), 0
            totals, links = [], []
            for lesson in range(count):
                if previous[lesson] > running:
                    running, running_at = previous[lesson], lesson
                totals.append(running + row[lesson])
                links.append(running_at)
            best.append(totals)
            back.append(links)
        lesson = max(range(count), key=best[-1].__getitem__)
        chosen = [0] * len(pages)
        for index in range(len(pages) - 1, -1, -1):
            chosen[index] = lesson
            lesson = back[index][lesson]
        return {page: self.lessons[chosen[i]] for i, (page, _) in enumerate(pages)}


def lesson_ranges(questions: List[Dict[str, Any]], first_page: int = 1) -> List[Tuple[str, str, int, int]]:
    """(number, title, first page, last page) of each lesson. A lesson's exercise is at its end, so
    lesson N runs from the page after lesson N-1's last question to its own last question."""
    last_page: Dict[Tuple[str, str], int] = {}
    order: List[Tuple[str, str]] = []
    for question in sorted(questions, key=lambda q: q.get("seq", 0)):
        key = (question.get("lesson_number", ""), question.get("lesson_title", ""))
        if not key[0]:
            continue
        if key not in last_page:
            order.append(key)
        last_page[key] = max(last_page.get(key, 0), question.get("page") or 0)
    ranges = []
    start = first_page
    for key in order:
        end = last_page[key]
        if end >= start:
            ranges.append((key[0], key[1], start, end))
            start = end + 1
    return ranges


def lesson_texts(questions: List[Dict[str, Any]], pages: Dict[int, str]) -> List[Tuple[str, str, str]]:
    """Splits a textbook's pages into lessons. A lesson's exercise is at its end, so lesson N runs
    from the page after lesson N-1's last question to its own last question."""
    last_page: Dict[Tuple[str, str], int] = {}
    order: List[Tuple[str, str]] = []
    for question in sorted(questions, key=lambda q: q.get("seq", 0)):
        key = (question.get("lesson_number", ""), question.get("lesson_title", ""))
        if not key[0]:
            continue
        if key not in last_page:
            order.append(key)
        last_page[key] = max(last_page.get(key, 0), question.get("page") or 0)
    lessons = []
    start = min(pages) if pages else 1
    for key in order:
        end = last_page[key]
        text = "\n".join(pages[p] for p in range(start, end + 1) if p in pages)
        lessons.append((key[0], key[1], text + "\n" + " ".join(q["text"] for q in questions if (q.get("lesson_number"), q.get("lesson_title")) == key)))
        start = max(start, end + 1)
    return lessons
