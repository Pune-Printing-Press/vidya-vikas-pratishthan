"""Rule-based question extraction from the text of textbooks, guides and question papers.

Works on page text (from the PDF's text layer or OCR) in English and Marathi. It finds:
- lessons, from a table of contents, "Lesson 3" / "पाठ ३" headings, or "3. Title" at a page top;
- question sections: textbook exercises ("Exercise", "स्वाध्याय"), guide questions
  ("Additional questions", "अतिरिक्त प्रश्न") and model papers ("Model question paper",
  "नमुना प्रश्नपत्रिका");
- questions: numbered items, and lettered/numbered sub-items under an instruction such as
  "Answer the following" or "खालील प्रश्नांची उत्तरे लिहा"; answers ("Ans.", "उत्तर") are skipped;
- each question's type, printed marks and a difficulty estimate;
- the layout of model question papers (sections, question counts, marks, time).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional, Tuple

DEV_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
NUM = r"(?:\d{1,3}|[०-९]{1,3})"
DEV_LETTERS = "अआइईउऊएऐओऔ"
ROMAN = ("i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii")

# --------------------------------------------------------------------------- line patterns

RE_PAGE_NUMBER = re.compile(rf"^(?:page\s*)?{NUM}$", re.I)
LNUM = rf"{NUM}(?:\.{NUM})?"  # lesson number: "3" or "1.2"
RE_TOC_LINE = re.compile(
    rf"^({LNUM})\s*[.)]?\s+(\D.{{2,90}}?)\s*(?:\.{{2,}}|…+|-{{2,}}|\s)\s*({NUM})(?:\s*(?:[-–]|to|ते)\s*{NUM})?$"
)
# A contents line whose page numbers are unreadable (OCR): "2. वर्गसमीकरणे ...... ५ भम 30 54"
RE_TOC_LOOSE = re.compile(rf"^({LNUM})\s*[.)]?\s+([^\d.…][^.…]{{2,90}}?)\s*(?:\.{{4,}}|…{{2,}})")
# A contents line numbered unit.lesson whose page number was printed apart: "1.2 The Thief’s Story"
RE_TOC_DOTTED = re.compile(rf"^({NUM}\.{NUM})\s+([^\d\s].{{2,90}})$")
RE_LESSON_KEYWORD = re.compile(
    rf"^(?:lesson|chapter|unit|पाठ|प्रकरण|धडा|घटक)\s*(?:no\.?|क्र(?:मांक)?\.?)?\s*[:.\-–]?\s*({NUM})\s*[:.\-–)]?\s*(.*)$",
    re.I,
)
RE_TOP_NUM = re.compile(rf"^({NUM})\s*\.(?!\d)\s*(\S.*)$")  # "1. ..." (not "2.5 m")
# Figure labels printed beside a numbered question: "P T 3. In adjoining figure ..."
RE_FIGURE_LABELS = re.compile(rf"^(?:(?:[A-Z]|\d+(?:\.\d+)?°?)\s+){{1,8}}(?=({NUM})\.\s+\S)")
RE_FIGURE_REF = re.compile(r"\s*\bFig\.\s*\d+(?:\.\d+)?\b")
RE_TOP_TITLE = re.compile(rf"^({NUM})\s+(\w.*)$")  # "1 Similarity" (chapter opening page)
# "Q.1 ...", "Q1 ...", "Q 1. ...", "Que. 1", "प्र. १ ...", "प्रश्न १" (not a figure label such as "Q 3.5 M" or "Q 6 m")
RE_Q_HEAD = re.compile(
    rf"^(?:q\s*\.\s*|q(?=[\d०-९])|q\s+(?=[\d०-९]{{1,3}}\s*[.):]\s)|que\.?\s*|प्र\s*\.\s*|प्रश्न\s*(?:क्र\.?)?\s*)({NUM})(?!\.?[\d०-९])\s*[.):]?\s*(.*)$", re.I
)
# A boxed question number that OCR misread ("Q. E¥ Choose the correct option", "Q. (1 ] Fill in the
# blanks", "Qa. © Answer the following"): "Q." and up to six marks that are not a word, then an instruction.
RE_Q_HEAD_DAMAGED = re.compile(r"^\W{0,3}[A-Z]?Qa?\s*[.,]\s*(.{0,6}?)\s+([A-Z(].*)$")
RE_SECTION_HEAD = re.compile(r"^(?:section|विभाग)\s*[-:]?\s*([A-Eअ-ई])\b\s*[:.\-–]?\s*(.*)$", re.I)

def _label(body: str) -> re.Pattern:
    """'(x) text', 'x) text' or 'x. text' (a space is required after 'x.' so 'e.g.' is not a label)."""
    return re.compile(rf"^(?:\(\s*({body})\s*\)\s*|({body})\)\s*|({body})\.\s+)(\S.*)$")


RE_SUB_NUM = re.compile(rf"^(?:\(\s*({NUM})\s*\)\s*|({NUM})\)\s*)(\S.*)$")  # "(1) ..." or "1) ..."
RE_SUB_ROMAN = _label(r"ii|iii|iv|vi|vii|viii|ix|xi|xii")
RE_SUB_LETTER = _label(rf"[a-z]|[{DEV_LETTERS}]")  # "a. ...", "(a) ...", "अ) ..."
RE_SUB_UPPER = _label(r"[A-F]")  # "(A) ..."
RE_INLINE_ANSWER = re.compile(r"\s*[\[(]\s*(?:ans(?:wer)?|उत्तर)\s*[.:\-–][^\])]*[\])]", re.I)
RE_ANSWER = re.compile(r"^(?:ans(?:wer)?s?|solution|sol|उत्तर(?:े)?|उकल|स्पष्टीकरण)\s*[.:\-–)]", re.I)
RE_MARKS_SUFFIX = re.compile(
    rf"\s*(?:[\[(]\s*({NUM})\s*(?:marks?|m|गुण)?\s*[\])]|({NUM})\s*(?:marks?|गुण))\s*$", re.I
)
RE_TIME = re.compile(rf"(?:time|duration|वेळ)\s*[:\-–]?\s*({NUM}(?:\s*[½]|\.\d)?)\s*(hours?|hrs?|तास|minutes?|mins?|मिनिटे)", re.I)
RE_TOTAL_MARKS = re.compile(rf"(?:total\s*marks|max(?:imum)?\.?\s*marks|marks|एकूण\s*गुण|गुण)\s*[:\-–]\s*({NUM})", re.I)

HEADING_MAX_LEN = 60
RE_EXERCISE = re.compile(
    r"^(?:\W*)(?:exercises?|textbook\s+(?:exercises?|questions?)|questions?\s*(?:and|&)?\s*exercises?|"
    r"practice\s*set|problem\s*set|english\s+workshop|सराव\s*संच|संकीर्ण\s*प्रश्नसंग्रह|"
    r"स्वाध्याय|पाठ्यपुस्तकातील\s+(?:प्रश्न|स्वाध्याय)|पाठ्यपुस्तकातील\s+कृती)\b",
    re.I,
)
RE_ADDITIONAL = re.compile(
    r"(?:additional|extra|more|important|practice|activity|objective|subjective|अतिरिक्त|जादा|महत्त्वाचे|"
    r"वस्तुनिष्ठ|सराव|उपक्रम)\s*(?:questions?|प्रश्न|कृती)",
    re.I,
)
# A guide's own question sections, which follow its reprint of the textbook exercise: by marks
# ("2 MARKS QUESTIONS", "1 MARK MULTIPLE CHOICE QUESTIONS", "१ गुणाचे लघूत्तरी प्रश्न") or by name
# ("Questions and answers", "प्रश्नोत्तरे", "Different types of questions", "सरावासाठी प्रश्नसंच").
RE_GUIDE_SECTION = re.compile(
    r"^\W*(?:[\d०-९½]+\s*(?:marks?|गुणांचे|गुणाचे|गुणांच्या|गुणाच्या)(?=\s).{0,30}?(?:questions?|प्रश्न|कृती)|"
    r"questions?\s*(?:and|&)\s*answers?|प्रश्नोत्तरे|different\s+types\s+of\s+questions|प्रश्नांचे\s+प्रकार|"
    r"multiple\s+choice\s+questions|बहुपर्यायी\s+प्रश्न|सरावासाठी\s+(?:प्रश्नसंच|प्रश्न|उदाहरणे))\W*$",
    re.I,
)
# A guide's study notes before its questions: their numbered points are not questions.
RE_GUIDE_NOTES = re.compile(r"^\W*(?:important\s+points|summary|महत्त्वाचे\s+मुद्दे|सारांश)\W*$", re.I)
RE_MODEL_PAPER = re.compile(
    r"(?:model|sample|practice|board|specimen|activity\s*sheet|नमुना|सराव|आदर्श|मॉडेल|कृतिपत्रिका)\s*"
    r"(?:question\s*)?(?:paper|प्रश्नपत्रिका|कृतिपत्रिका)",
    re.I,
)
# The board's paper at the end of a guide: "BOARD'S QUESTION PAPER : JULY 2025",
# "Board's Activity Sheet : July 2022", "बोर्डाची कृतिपत्रिका : जुलै २०२५" (also each page's header).
RE_BOARD_PAPER = re.compile(
    r"^\W{0,3}(?:board\s*['’`]?\s*s\s+(?:question\s+paper|activity\s+sheet)|"
    r"बोर्डा(?:ची|ंची)\s+(?:\S\s+)?(?:प्रश्\s*नपत्रिका|कृतिपत्रिका))\s*[:(]",
    re.I,
)
# Lesson text that follows an exercise in a textbook ("Let's learn.", "Ex. (2)", "Activity : ...").
RE_EXERCISE_END = re.compile(
    r"^(?:let[’']?s\s+(?:learn|recall|study|think|discuss|remember)|let\s+us\s+(?:learn|recall|study)|"
    r"ex\.\s*\(?\d|example\s*\(?\d|solution\s*:|activity\b|ict\s+tools|for\s+more\s+information|"
    r"चला,?\s*\S+\s*करूया|चला,?\s*शिकूया|जरा\s+आठवूया|हे\s+लक्षात\s+ठेवूया|उदा\.?\s*\(?[0-9०-९]|उकल\s*:|कृती\s*:)",
    re.I,
)
# The "* * *" printed where a lesson ends (only at the foot of a page: on a two-column page read
# as one, the other column's text may follow it).
RE_END_STARS = re.compile(r"^\*(?:\s*\*){2,}$")
# The answer key at the back of a textbook: nothing after it is a question.
RE_ANSWER_KEY = re.compile(r"^(?:answers?|answer\s+key|उत्तरसूची|उत्तरे)\s*[:.]?$", re.I)
# Star marks on challenging questions (Balbharati's star prints as "ê" or "«" in the text layer).
RE_STAR = re.compile(r"(?:^|(?<=\s))[ê«★☆✱]")
# Map and graph tasks in a lesson's activity boxes ("Read the graph in fig 7.5 and answer the
# following questions:", "Show the following in the outline map of India.").
MAP_GRAPH_WORDS = r"(?:(?<!concept )(?<!mind )\bmaps?\b|\bgraphs?\b|pie[- ]?charts?|bar diagram|choropleth|नकाशा|आलेख)"
RE_TASK_START = re.compile(
    r"^(?:read|study|observe|look at|see|show|mark|locate|draw|prepare|construct|plot|use|with the help of|"
    r"on the basis of|answer the (?:following )?questions|answer the following)\b",
    re.I,
)
RE_TASK_TOPIC = re.compile(MAP_GRAPH_WORDS + r"|\bfig(?:ure)?\.?\s*:?\s*\d", re.I)
# Headings of the boxes in a lesson ("Do you know ?", "Geographical explanation"): a task ends there.
RE_BOX_HEADING = re.compile(
    r"^(?:do you know|let[’']?s (?:learn|recall|think|remember|discuss)|let us find out|geographical explanation|"
    r"use your brain power|try this|can you (?:tell|recall)|give it a try|remember this|always remember|"
    r"think about it|find out|observe and discuss|you would like to know|it is interesting to know|"
    r"make friends with maps|activity\b|ict tools|for more information)\s*[.!?:\-]*\s*$",
    re.I,
)
RE_CAPTION = re.compile(r"^fig(?:ure)?\.?\s*:?\s*\d", re.I)
# The question can't be answered without a printed figure: "in fig 7.5", "the following graph".
RE_NEEDS_FIGURE = re.compile(
    r"\bfig(?:ure)?\.?\s*:?\s*\d|\b(?:following|above|given|this|these|adjoining)\s+(?:maps?|graphs?|pie[- ]?charts?)\b"
    r"|\b(?:read|study|observe)\s+(?:the\s+)?(?:maps?|graphs?)",
    re.I,
)
RE_OUTLINE_MAP = re.compile(r"outline map", re.I)
RE_MAP_BOX = re.compile(r"^make friends with maps\s*[!.]?\s*$", re.I)
RE_TASK_LABEL = re.compile(r"^[A-Z][\w ]{1,30}:\s*")
# A graph's axis labels read into the text: "100 % 90 % 80 % ..." or "12% 10% 8%".
RE_AXIS_TICKS = re.compile(r"(?:\b\d{1,3}(?:\.\d+)?\s?%\s*){3,}")
RE_MAP_WORD = re.compile(r"(?<!concept )(?<!mind )\bmaps?\b|choropleth|नकाशा", re.I)
RE_GRAPH_WORD = re.compile(r"\bgraphs?\b|pie[- ]?charts?|bar diagram|आलेख", re.I)
# A question inside an activity: a question word or an instruction ("Colour Brazil ... name them.").
RE_TASK_SUB = re.compile(
    r"^(?:what|why|how|when|where|which|who|whose|is|are|does|do|can|in which|out of|considering|according|"
    r"name|show|mark|locate|draw|colour|color|shade|label|indicate|write|find|calculate|compare|tell|state|"
    r"identify|classify|prepare|give|explain|describe|correlate|answer)\b",
    re.I,
)


def clean_answer(lines: List[str]) -> str:
    """A guide's whole answer text, without page headers and footers."""
    text = "\n".join(line for line in lines if line.strip())
    text = RE_GUIDE_HEADER.sub("", text)
    text = re.sub(r"[ \t]{2,}", " ", text).strip(" :-–")
    return text


def needs_figure(question_type: str, text: str) -> bool:
    """A map or graph question that refers to a figure printed in the book (papers can't show it)."""
    if question_type not in ("map", "graph") and not re.search(MAP_GRAPH_WORDS, text[:300], re.I):
        return False
    if RE_OUTLINE_MAP.search(text) and not re.search(r"\bfig(?:ure)?\.?\s*:?\s*\d", text, re.I):
        return False  # a blank outline map is handed out with the paper
    return bool(RE_NEEDS_FIGURE.search(text))


# A paper's page footer read into the last question on the page: "10th- Practice Exam (Geography) 10Q120-1A (P.T.O.)".
RE_PAPER_FOOTER = re.compile(r"\s*(?:\S{0,6}\s*)?\b1?0\s*\w{0,2}\s*-?\s*(?:practice|preliminary|prelim|board)\s+exam\b.*$|\s*\(?\s*P\.?\s*T\.?\s*O\.?\s*\)?\s*$", re.I | re.S)


RE_GUIDE_NOTE = re.compile(r"^\d{1,2}\.\d{1,2}\s+[A-Z][^:?]{2,60}:")
# A guide's running page header: "8 GEOGRAPHY DIGEST : STANDARD X" or "HISTORY DIGEST : STD. X 12".
RE_GUIDE_HEADER = re.compile(r"\s*\b\d{0,3}\s*[A-Z][A-Z &.\-]*\bDIGEST\s*:\s*(?:STANDARD|STD\.?)\s*X\b\s*\d{0,3}")

RE_INSTRUCTIONS = re.compile(r"^(?:general\s+)?(?:instructions?|notes?|सूचना)\s*[:\-–]?\s*$", re.I)
RE_PAPER_HEADER_META = re.compile(
    r"^\W*(?:std\.?|standard|seat\s*(?:no\.?|number)|date|time|pages?|"
    r"(?:total|max(?:imum)?\.?)\s*marks|paper\s*(?:no\.?|code)|activity\s*sheet|"
    r"\d{2}q\d{3}[-–]1a|p\.?\s*t\.?\s*o\.?|इ\.?|इयत्ता|बैठक\s*क्र\.?|दिनांक|"
    r"वेळ|पाने|कृतिपत्रिका)(?:\b|(?=\s|[:.]))",
    re.I,
)

INSTRUCTION_WORDS = re.compile(
    r"(answer the following|answer in|answers? to the following|following questions|choose the|select the|"
    r"correct alternative|correct option|fill in|complete the|match the|give .{0,20}reasons?|distinguish|"
    r"write short notes?|write notes?|explain the following|define the following|state whether|true or false|"
    r"name the following|solve the following|\bfollowing\b|answer any|attempt any|do as directed|identify|rewrite|"
    r"खालील|पुढील|योग्य पर्याय|रिकाम्या|गाळलेल्या|जोड्या|कारणे|फरक|टीपा|टिपा|उत्तरे लिहा|चूक की बरोबर|"
    r"बरोबर की चूक|सोडवा|एका वाक्यात|एका शब्दात|पूर्ण करा|सांगा)",
    re.I,
)
QUESTION_START = re.compile(
    r"^(what|why|how|when|where|which|who|whom|whose|define|explain|describe|write|give|state|name|list|"
    r"mention|distinguish|differentiate|compare|identify|find|calculate|solve|prove|show|draw|complete|"
    r"fill|choose|select|match|classify|discuss|elaborate|justify|derive|evaluate|simplify|determine|"
    r"answer|is|are|does|do|can|will|would|should|did|has|have)\b",
    re.I,
)
MARATHI_QUESTION_END = re.compile(
    r"(लिहा|करा|सांगा|द्या|ओळखा|सोडवा|काढा|शोधा|स्पष्ट करा|सिद्ध करा|वर्णन करा|ठरवा|निवडा|जुळवा|लावा|"
    r"दाखवा|काय|का|कसे|कोणते|कोणता|कोणती|कोण|केव्हा|कोठे|किती)\s*[.?!।]?\s*$"
)

TYPE_RULES: List[Tuple[str, re.Pattern]] = [
    ("mcq", re.compile(r"choose the|select the|correct alternative|correct option|multiple choice|mcq|योग्य पर्याय|पर्याय निवडा", re.I)),
    ("true_false", re.compile(r"true or false|true/false|state whether|चूक की बरोबर|बरोबर की चूक", re.I)),
    ("fill_in_the_blank", re.compile(r"fill in|blanks?|_{3,}|\.{6,}|रिकाम्या|गाळलेल्या", re.I)),
    ("match_the_following", re.compile(r"match the|match column|pairs|जोड्या", re.I)),
    ("one_word", re.compile(r"one word|name the|एका शब्दात|नावे लिहा", re.I)),
    ("map", re.compile(r"(?<!concept )(?<!mind )\bmaps?\b|नकाशा|नकाशात", re.I)),
    ("graph", re.compile(r"\bgraph(?:s|ically|ical)?\b|pie[- ]?charts?|bar diagram|histogram|frequency polygon|आलेख|स्तंभालेख", re.I)),
    ("long_answer", re.compile(r"in detail|describe|elaborate|discuss|essay|long answer|derive|prove|सविस्तर|वर्णन करा|सिद्ध करा|निबंध", re.I)),
    ("diagram", re.compile(r"\bdraw\b|diagram|figure|आकृती", re.I)),
    ("numerical", re.compile(r"\bsolve\b|calculate|compute|find the value|evaluate|simplify|सोडवा|किंमत काढा|गणिते", re.I)),
]
EASY_TYPES = {"mcq", "true_false", "fill_in_the_blank", "match_the_following", "one_word"}


def clean(text: str) -> str:
    text = unicodedata.normalize("NFC", text).replace("\u200d", "").replace("\u200c", "")
    return " ".join(text.split())


def to_int(value: str) -> int:
    return int(value.translate(DEV_DIGITS))


def lesson_no(text: str) -> str:
    """'०३' -> '3', '1.02' -> '1.2'."""
    return ".".join(str(to_int(part)) for part in text.split("."))


def norm_title(text: str) -> str:
    return re.sub(r"[\W_\d०-९]+", "", text.casefold())


def is_question_like(text: str) -> bool:
    text = text.strip()
    return (
        "?" in text
        or bool(re.search(r"_{3,}|\.{6,}", text))
        or bool(QUESTION_START.match(text))
        or bool(MARATHI_QUESTION_END.search(text))
        or bool(INSTRUCTION_WORDS.search(text))
    )


def is_instruction(text: str) -> bool:
    text = split_marks(text.strip())[0]
    return "?" not in text and (bool(INSTRUCTION_WORDS.search(text)) or text.endswith(":"))


def q_heading(line: str) -> Optional[str]:
    """The text of a question heading ("Q.2 Give reasons :" -> "Give reasons :"), also when OCR misread
    its boxed number; None if the line is not one."""
    match = RE_Q_HEAD.match(line)
    if match:
        return match.group(2)
    match = RE_Q_HEAD_DAMAGED.match(line)
    if match and not re.search(r"[a-z]{2}|[ऀ-ॿ]", match.group(1)):
        rest = re.sub(r"^\(\s*[\d०-९]{1,2}\s*\)\s*", "", match.group(2))  # "Q. (3) Choose ..." -> "Choose ..."
        if len(rest) <= 200 and is_instruction(rest):
            return rest
    return None


def split_marks(text: str) -> Tuple[str, int]:
    match = RE_MARKS_SUFFIX.search(text)
    if not match:
        return text, 0
    value = match.group(1) or match.group(2)
    return text[: match.start()].rstrip(" :-–"), to_int(value)


def classify(instruction: str, text: str) -> str:
    combined = f"{instruction} {text}"
    for name, pattern in TYPE_RULES:
        # A map or graph question says so near its start, not in a long passage read with it.
        if pattern.search(combined[:300] if name in ("map", "graph") else combined):
            return name
    if re.search(r"\(\s*[a-d]\s*\).*\(\s*[a-d]\s*\)", text, re.I | re.S):
        return "mcq"
    return "short_answer"


def estimate_difficulty(question_type: str, text: str, marks: int) -> str:
    if marks:
        return "easy" if marks <= 1 else "medium" if marks <= 3 else "hard"
    if question_type in EASY_TYPES:
        return "easy"
    if question_type == "long_answer":
        return "hard"
    if question_type == "numerical" and len(text) > 220:
        return "hard"
    if question_type == "short_answer" and len(text) < 80 and re.match(r"^(define|what is|what are|व्याख्या)", text, re.I) and not re.search(r"differen|compar|फरक", text, re.I):
        return "easy"
    return "medium"


# --------------------------------------------------------------------------- parser state


@dataclass
class Item:
    text: List[str]
    page: int
    marks: int = 0
    starred: bool = False
    answer: List[str] = field(default_factory=list)  # the guide's "Ans." text for this question

    def joined(self) -> str:
        return "\n".join(part for part in self.text if part)


@dataclass
class Group:
    """A numbered item or Q-heading, with any sub-questions under it."""

    head: Item
    q_prefixed: bool  # opened by "Q.1"/"प्र.१": plain "1." lines are then sub-questions
    subs: List[Item] = field(default_factory=list)
    sub_style: Optional[str] = None
    last_label: str = ""
    answer_mode: bool = False
    answer_target: Optional[Item] = None
    loose: bool = False  # opened by an unnumbered line ending in ":"; prose after it ends it


@dataclass
class Region:
    """A model question paper inside the document."""

    title: str
    total_marks: int = 0
    duration_minutes: int = 0
    general_instructions: List[str] = field(default_factory=list)
    sections: List[Dict[str, Any]] = field(default_factory=list)
    reading_materials: List[Dict[str, str]] = field(default_factory=list)


RE_READING_MATERIAL = re.compile(
    r"\bread\s+(?:the\s+)?following\s+(?P<kind>unseen\s+)?(?P<type>passage|extract|poem)\b"
    r"|(?P<local_type>गद्यांश|उतारा|कविता)(?:\s+वाचून|\s+वाचा)?",
    re.I,
)
RE_ACTIVITY_LABEL = re.compile(
    r"\bA\s*[2-9]\s*[.)]\s*|\s\(?[2-9१-९]\s*[.)]\s*|\s\(?[आइईउऊऋ]\s*[.)]\s*",
    re.I,
)
RE_READING_DIRECTIVE = re.compile(
    r"^(?:(?:and\s+)?(?:complete|answer|do|attempt)\s+(?:the\s+)?(?:following\s+)?(?:activities|questions?)"
    r"|(?:सर्व\s+)?(?:कृती|प्रश्न)\s+(?:पूर्ण\s+करा|सोडवा|करा|लिहा))[\s:;,.–-]*",
    re.I,
)


def _reading_material(source: str) -> Optional[Dict[str, str]]:
    """The passage or poem in one question's text, without its instructions and activities."""
    match = RE_READING_MATERIAL.search(source)
    if not match:
        return None
    match_type = match.group("type") or match.group("local_type")
    kind = "poem" if match_type.casefold() in ("poem", "कविता") else "passage"
    body = source[match.end():]
    first_activity = re.search(
        r"\bA\s*1\s*[.)]\s*|(?:^|\s)\(?(?:1|१|अ)\s*[.)]\s*",
        body,
        re.I,
    )
    candidates = [body]
    if first_activity:
        before = body[:first_activity.start()]
        after = body[first_activity.end():]
        prompt_end = re.search(r"[:.।]\s+", after)
        if prompt_end and prompt_end.start() < 140:
            after = after[prompt_end.end():]
        candidates = [before, after]
    cleaned = []
    for candidate in candidates:
        next_activity = RE_ACTIVITY_LABEL.search(candidate)
        if next_activity:
            candidate = candidate[:next_activity.start()]
        candidate = re.sub(r"\s+", " ", candidate).strip(" :-–.")
        candidate = RE_READING_DIRECTIVE.sub("", candidate).strip(" :-–.")
        if len(re.sub(r"\W", "", candidate)) >= 80:
            cleaned.append(candidate)
    if not cleaned:
        return None
    return {
        "kind": kind,
        "title": "Uploaded passage" if kind == "passage" else "Uploaded poem",
        "text": max(cleaned, key=len),
    }


def extract_reading_materials(questions: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    """Extract prose/poetry stimuli embedded in an uploaded model-paper question."""
    materials = []
    for question in questions:
        if question.get("origin") != "model_paper":
            continue
        # Sub-questions under one passage all carry it in their heading: read it from there, so a
        # sub-question's own text isn't taken as part of the passage, and keep it only once.
        material = _reading_material(question.get("heading", "")) or _reading_material(question.get("text", ""))
        if material and material not in materials:
            materials.append(material)
    return materials


class DocumentParser:
    def __init__(self, source_type: str, language: str):
        self.source_type = source_type
        self.language = language
        self.toc: Dict[str, str] = {}  # lesson number ("3", "1.2") -> title, in book order
        self.toc_start: Dict[str, int] = {}  # lesson number -> first page, where the contents gives it
        self.lesson_number = ""
        self.lesson_title = ""
        self.lesson_seen = source_type == "question_paper"
        self.origin = "model_paper" if source_type == "question_paper" else ("guide" if source_type == "guide" else "")
        self.in_exercise = False
        self.lesson_exercise_count = 0
        self.candidates: List[Dict[str, Any]] = []
        self.group: Optional[Group] = None
        self.questions: List[Dict[str, Any]] = []
        self.region: Optional[Region] = None
        self.regions: List[Region] = []
        self.collect_instructions = False
        self.done = False
        self.pending_star = False
        self.last_top = 0
        self.task: Optional[Dict[str, Any]] = None  # a map/graph activity being read
        self.paper_started = False  # a question paper's Q.1 has been reached
        self.final_paper = False  # inside a guide's board paper (its last pages): no more lessons
        if source_type == "question_paper":
            self._open_region("Question paper")

    # ----------------------------------------------------------------- lessons / regions

    def read_toc(self, pages: List[Tuple[int, str]]) -> set:
        """Reads the contents page: the early page with the most contents-like lines, plus adjacent
        pages that continue it (a syllabus table elsewhere can also look like a contents list)."""
        found: Dict[int, list] = {}
        for page, text in pages[:20]:
            # "1.2 Title" lines without page numbers only count on a page headed Contents/Index.
            dotted = bool(re.search(r"(?i)\b(?:contents|index)\b|अनुक्रमणिका|अनुक्रम", text))
            # OCR'd contents tables start lines with the table's rule: "| 3. Life Processes ...".
            lines = [re.sub(r"^[|\[\]~—\-\s]+", "", clean(line)) for line in text.splitlines()]
            entries = [
                RE_TOC_LINE.match(line) or RE_TOC_LOOSE.match(line) or (RE_TOC_DOTTED.match(line) if dotted else None)
                for line in lines
            ]
            entries = [m for m in entries if m]
            if len(entries) >= 4:
                found[page] = entries
        if not found:
            return set()
        # A page headed Contents/Index wins over, say, a page listing the board paper's question pattern.
        headed = [page for page in found if re.search(r"(?i)\b(?:contents|index)\b|अनुक्रमणिका|अनुक्रम", dict(pages).get(page, ""))]
        best = max(headed or found, key=lambda page: len(found[page]))
        toc_pages = {best}
        for step in (-1, 1):
            page = best + step
            while page in found:
                toc_pages.add(page)
                page += step
        for page in sorted(toc_pages):
            for match in found[page]:
                title = split_marks(match.group(2).strip(" .…-"))[0]
                if len(norm_title(title)) >= 3:
                    self.toc.setdefault(lesson_no(match.group(1)), title)
                    if match.re is RE_TOC_LINE:
                        self.toc_start.setdefault(lesson_no(match.group(1)), to_int(match.group(3)))
        return toc_pages

    def lesson_start(self, line: str, position: int) -> Optional[Tuple[str, str]]:
        # Scanned headings carry marks from the heading's box: "= ७. गवताचे पाते )", "§ ८ अ वाट पाहताना )".
        boxed = bool(re.match(rf"^[=§~*#•·|]\s*{NUM}", line) or re.search(r"\s[)\]|]\s*$", line))
        if boxed:
            line = re.sub(r"\s+[)\]|]\s*$", "", re.sub(r"^[=§~*#•·|]\s*", "", line))
        match = RE_LESSON_KEYWORD.match(line)
        if match and len(line) <= 100:
            number = str(to_int(match.group(1)))
            title = match.group(2).strip() or self.toc.get(number, "")
            return number, title
        if len(line) > 90 or "?" in line:
            return None
        # A numbered ALL-CAPS heading can sit anywhere on a two-column page ("2. LOCATION AND EXTENT").
        caps_heading = bool(self.toc) and bool(RE_TOP_NUM.match(line)) and line.upper() == line and len(line) >= 10
        if position > 5 and not caps_heading:
            return None
        match = RE_TOP_NUM.match(line)
        dotted_toc = any("." in number for number in self.toc)
        if self.source_type == "guide" and dotted_toc:
            # A guide's "1.3= ON WINGS OF COURAGE" or a bare "3.2" heading: the next lessons by number.
            dotted = re.match(r"^\W{0,3}(\d{1,2}\.\d{1,2})\s*(?:=|$)", line)
            if dotted:
                upcoming = dict(self.upcoming_toc_lessons())
                if dotted.group(1) in upcoming:
                    return dotted.group(1), upcoming[dotted.group(1)]
        if caps_heading and match and self.source_type == "guide" and not dotted_toc:
            # "5. PROBABILITY 117": the next lesson, even if OCR garbled its contents entry.
            number = lesson_no(match.group(1))
            current = int(self.lesson_number) if self.lesson_number.isdigit() else 0
            toc_title = self.toc.get(number, "")
            garbled = not toc_title or "�" in toc_title
            if number == str(current + 1) and garbled:
                title = re.sub(r"\s+\d{1,3}$", "", match.group(2)).strip()
                return number, title.title() if title.upper() == title else title
        if self.toc:
            key = norm_title(match.group(2) if match else line)
            if len(key) >= 4:
                for number, title in self.toc.items():
                    if norm_title(title) == key:
                        return number, title
                # Headings that only resemble a later contents entry: "FIELD VISIT" for
                # "Field Visit  Practical Geography", or OCR's "चल्ांतील" for "चलांतील".
                heading_number = lesson_no(match.group(1)) if match else ""
                heading_title = (match.group(2) if match else line).strip()
                if heading_title.upper() == heading_title:
                    heading_title = heading_title.title()
                for number, title in self.upcoming_toc_lessons() if len(key) >= 4 else []:
                    toc_key = norm_title(title)
                    if toc_key.startswith(key) and (len(key) >= 8 or (len(key) >= 4 and number == heading_number)):
                        # The contents line may carry extra columns; the heading is the real title.
                        return number, heading_title
                    if number == heading_number and len(toc_key) >= 6 and key.startswith(toc_key):
                        return number, title  # "9. HERITAGE MANAGEMENT" for the textbook's "Heritage"
                    if len(key) >= 6 and SequenceMatcher(None, toc_key, key).ratio() >= 0.85:
                        return number, title
            return None
        # No table of contents: "N. Short Title" (or "N Short Title" as the first line) at the top of a
        # page, with N = the next lesson number.
        if match and re.search(r"\s[0-9०-९%&]{1,2}$", match.group(2)):
            # A stray OCR mark after the title: "१. तू बुद्धी दे 2".
            match = RE_TOP_NUM.match(re.sub(r"\s+[0-9०-९%&]{1,2}$", "", line))
        if not match and position == 1:
            # OCR may read a rule after the number: "4 | भौमितिक रचना".
            match = RE_TOP_TITLE.match(re.sub(rf"^({NUM})\s*[|।]\s*", r"\1 ", line))
        if (
            match
            and self.region is None
            # A short heading may sit below OCR'd border ornaments.
            and (position <= 2 or (position <= 4 and len(match.group(2).split()) <= 3))
            and (not match.group(2).rstrip().endswith((".", ":", "।")) or match.group(2).rstrip().endswith("..."))
            and not re.search(r"[,;\d०-९]", match.group(2))
            and not is_question_like(match.group(2))
            and len(match.group(2).split()) <= 8
        ):
            number = to_int(match.group(1))
            current = int(self.lesson_number) if self.lesson_number.isdigit() else 0
            # One lesson's heading may be unreadable in a scan, so the next-but-one is accepted too.
            # A boxed heading is clearly a lesson title: lessons whose headings were pictures may lie between.
            ahead = 6 if boxed else 2
            if number == current + 1 or (self.source_type != "question_paper" and current and current < number <= current + ahead):
                return str(number), match.group(2).strip()
        return None

    def pages_from_contents(self, pages: List[Tuple[int, str]]) -> Optional[Dict[int, Tuple[str, str]]]:
        """Each page's lesson from the contents' start pages, for a scanned guide whose chapter
        headings are pictures. Entries whose page number is unreadable merge into the lesson before."""
        last_page = max((page for page, _ in pages), default=0)
        starts: List[Tuple[int, str]] = []
        for number in self.toc:
            start = self.toc_start.get(number)
            if start and 1 <= start <= last_page and (not starts or start > starts[-1][0]):
                starts.append((start, number))
        if len(starts) < 2:
            return None
        mapping: Dict[int, Tuple[str, str]] = {}
        for index, (start, number) in enumerate(starts):
            end = starts[index + 1][0] - 1 if index + 1 < len(starts) else last_page
            for page in range(start, end + 1):
                mapping[page] = (number, self.toc[number])
        return mapping

    def upcoming_toc_lessons(self) -> List[Tuple[str, str]]:
        """Contents entries after the current lesson, in book order."""
        numbers = list(self.toc)
        if self.lesson_number in self.toc:
            start = numbers.index(self.lesson_number) + 1
        elif self.lesson_number.isdigit():
            # The current lesson is missing from the contents (OCR): the entries numbered after it.
            return [(n, t) for n, t in self.toc.items() if n.split(".")[0].isdigit() and int(n.split(".")[0]) > int(self.lesson_number)]
        else:
            start = 0 if not self.lesson_number else len(numbers)
        return [(number, self.toc[number]) for number in numbers[start:]]

    def begin_lesson(self, number: str, title: str) -> None:
        title = title.strip(" |:;—-")  # OCR leaves rules and stray marks around headings
        self.close_group()
        self.finish_lesson()
        self.close_region()
        self.lesson_number, self.lesson_title, self.lesson_seen = number, title, True
        self.in_exercise = False
        self.lesson_exercise_count = 0
        self.last_top = 0
        if self.source_type == "guide":
            self.origin = "guide"

    def finish_lesson(self) -> None:
        # A textbook lesson without an "Exercise" heading: keep its clearly question-like items.
        if self.source_type == "textbook" and self.lesson_exercise_count == 0:
            self.questions.extend(self.candidates)
        self.candidates = []

    def _open_region(self, title: str) -> None:
        self.region = Region(title=title)
        self.regions.append(self.region)

    def close_region(self) -> None:
        self.region = None
        self.collect_instructions = False
        if self.source_type == "guide" and self.origin == "model_paper":
            self.origin = "guide"

    # ----------------------------------------------------------------- questions

    def collecting(self) -> bool:
        return self.region is not None or self.lesson_seen

    def item(self, text: List[str], page: int) -> Item:
        """A new question item; a star printed just above it marks it as challenging."""
        starred, self.pending_star = self.pending_star, False
        return Item(text, page, starred=starred)

    def emit(
        self,
        text: str,
        page: int,
        marks: int,
        instruction: str,
        strict: bool,
        starred: bool = False,
        activity: bool = False,
        answer: Optional[List[str]] = None,
    ) -> None:
        text = RE_PAPER_FOOTER.sub("", RE_INLINE_ANSWER.sub("", text))
        text = RE_GUIDE_HEADER.sub("", text)
        starred = starred or bool(RE_STAR.search(text))  # textbooks star-mark challenging questions
        figure = needs_figure(classify(instruction, text), f"{instruction} {text}")
        text = RE_STAR.sub(" ", text)
        if classify(instruction, text) == "graph":
            text = RE_AXIS_TICKS.sub(" ", text)
        if not figure:
            text = RE_FIGURE_REF.sub("", text)  # keep "fig 7.5" where the reader must look at the figure
        text = re.sub(r"[ \t]{2,}", " ", text).strip(" :-–")
        # Figure labels left after the last sentence: "... find BQ. D C M" -> "... find BQ."
        text = re.sub(r"([.?])(?:\s+(?:[A-Z]|\d+(?:\.\d+)?°?))+$", r"\1", text)
        if len(re.sub(r"\W", "", text)) < 3:
            return
        if strict and not is_question_like(text) and not instruction:
            return
        if self.origin == "notes":
            return  # a guide's study notes
        question_type = classify(instruction, text)
        if instruction and "?" not in text:
            label_free = re.sub(r"^\(?[A-Fअ-ई]\)\s*", "", instruction)
            text = f"{label_free.rstrip(' :.।')}: {text}"
        record = {
            "lesson_number": "" if self.region else self.lesson_number,
            "lesson_title": self.region.title if self.region else (self.lesson_title or "Untitled lesson"),
            "origin": self.origin or "textbook",
            "question_type": question_type,
            "text": text,
            "heading": instruction,  # the instruction (and any passage) this question sits under
            "marks": marks,
            "difficulty": "hard" if starred else estimate_difficulty(question_type, text, marks),
            "page": page,
            "needs_figure": figure,
            "answer": clean_answer(answer or []),
        }
        if activity:
            self.questions.append(record)
            return
        if self.source_type == "textbook" and not self.in_exercise and self.region is None:
            if is_question_like(text):
                self.candidates.append(record)
            return
        if self.source_type == "textbook":
            self.lesson_exercise_count += 1
        self.questions.append(record)

    def close_group(self) -> None:
        group, self.group = self.group, None
        if group is None:
            return
        head_text, head_marks = split_marks(group.head.joined())
        if self.source_type == "guide" and RE_GUIDE_NOTE.match(head_text) and "?" not in head_text:
            return  # a guide's numbered study notes ("1.1 Field visit : ..."), not questions
        if not head_marks and self.region is not None and group.q_prefixed:
            # Papers print a question's marks as a bare number at the end: "Q.1. Match the following. 4"
            bare = re.match(rf"^(.*?\S)\s+({NUM})$", head_text)
            if bare and to_int(bare.group(2)) <= 20:
                head_text, head_marks = bare.group(1), to_int(bare.group(2))
        strict = self.source_type == "guide" and self.origin == "guide" and self.region is None
        if len(group.subs) >= 2 and classify(head_text, "") == "match_the_following":
            # A "match the columns" exercise is one question: its rows are not questions of their own.
            rows = [f"({index}) {split_marks(sub.joined())[0]}" for index, sub in enumerate(group.subs, 1)]
            self.emit(
                "\n".join([head_text.rstrip(" :.") + ":", *rows]),
                group.head.page,
                head_marks,
                "",
                strict=False,
                starred=group.head.starred,
                answer=[part for item in (group.head, *group.subs) for part in item.answer],
            )
            if self.region is not None:
                self.add_section(head_text, 1, head_marks, [head_marks], sample=head_text)
        elif group.subs:
            self.share_answers(group)
            per_marks = []
            for sub in group.subs:
                text, marks = split_marks(sub.joined())
                per_marks.append(marks)
                self.emit(
                    text,
                    sub.page,
                    marks or self._share(head_marks, len(group.subs)),
                    head_text,
                    strict=strict and not head_text,
                    starred=sub.starred or group.head.starred,
                    answer=sub.answer,
                )
            if self.region is not None:
                self.add_section(head_text, len(group.subs), head_marks, per_marks)
        else:
            self.emit(head_text, group.head.page, head_marks, "", strict=strict, starred=group.head.starred, answer=group.head.answer)
            if self.region is not None:
                self.add_section("", 1, head_marks, [head_marks], sample=head_text)

    @staticmethod
    def _share(total: int, count: int) -> int:
        return total // count if total and count and total % count == 0 else 0

    def add_section(self, heading: str, count: int, marks: int, per_marks: List[int], sample: str = "") -> None:
        marks_each = self._share(marks, count) or next((m for m in per_marks if m), 0)
        sections = self.region.sections
        if not heading and sections and not sections[-1]["title"] and sections[-1]["marks_per_question"] == marks_each:
            sections[-1]["question_count"] += 1  # consecutive standalone questions with equal marks
            return
        sections.append(
            {
                "title": heading,
                "instructions": "",
                "question_type": classify(heading, sample),
                "question_count": count,
                "marks_per_question": marks_each,
            }
        )

    def in_sequence(self, number: int) -> bool:
        """A top-level number continues the numbering, near enough: two-column pages can read
        "1, 3, 5" before "2, 4, 6". "143." in a wrapped sentence is not in sequence."""
        if self.last_top == 0:
            return number <= 60
        return 1 <= number <= self.last_top + 3 and number != self.last_top

    @staticmethod
    def label_style(kind: str, label: str) -> str:
        if kind == "letter":
            if label in DEV_LETTERS:
                return "devanagari"
            return "roman" if label in ("i", "v", "x") else "letter"
        return kind

    @staticmethod
    def sub_item(line: str) -> Optional[Tuple[str, str, str]]:
        for kind, pattern in (("num", RE_SUB_NUM), ("roman", RE_SUB_ROMAN), ("letter", RE_SUB_LETTER), ("upper", RE_SUB_UPPER)):
            match = pattern.match(line)
            if match:
                label = next(g for g in match.groups()[:-1] if g)
                return kind, label, match.groups()[-1]
        return None

    def handle_item_line(self, line: str, page: int) -> bool:
        """Returns True if the line was consumed as part of a question."""
        if self.source_type == "guide" and re.match(rf"^[*✱]\s*(?:\(\s*{NUM}\s*\)|{NUM}\s*[.)])", line):
            # Navneet stars important questions: "*(2) How are Brazil and India different ...".
            line = re.sub(r"^[*✱]\s*", "", line)
            self.pending_star = True
        q_head = q_heading(line)
        section_head = RE_SECTION_HEAD.match(line)
        top = RE_TOP_NUM.match(line)
        if (
            self.origin == "notes"
            and not (top or self.sub_item(line))
            and len(line) <= 200
            and INSTRUCTION_WORDS.search(line)
        ):
            # An unnumbered instruction ("वाक्यरूपांतर : पुढील वाक्ये ...") ends the guide's notes.
            self.close_group()
            self.origin = "guide"
        group = self.group

        if self.source_type == "question_paper" and not self.paper_started:
            if not (q_head is not None or section_head):
                return True  # the paper's instructions above Q.1 are not questions
            self.paper_started = True
        if q_head is not None or section_head:
            self.close_group()
            if self.origin == "notes":
                self.origin = "guide"  # the notes are over: questions follow
            rest = q_head if q_head is not None else section_head.group(2)
            self.group = Group(head=self.item([rest], page), q_prefixed=True)
            return True

        if top and not self.in_sequence(to_int(top.group(1))):
            top = None  # e.g. "143. In the given number..." wrapped from the previous line
        if top and not (group and group.q_prefixed and not is_instruction(top.group(2))):
            rest = top.group(2)
            if group and group.answer_mode and not (is_question_like(rest) or is_instruction(rest)):
                self.add_answer(group, line)
                return True  # a numbered point inside an answer
            self.close_group()
            self.last_top = to_int(top.group(1))
            self.group = Group(head=self.item([rest], page), q_prefixed=False)
            return True

        sub = self.sub_item(line)
        if group is None:
            if sub:
                # "(1) ...", "(2) ..." with no instruction above: each item is a question.
                kind, label, rest = sub
                self.group = Group(head=self.item([""], page), q_prefixed=False)
                self.group.sub_style = self.label_style(kind, label)
                self.group.last_label = label
                self.group.subs.append(self.item([rest], page))
                return True
            if is_instruction(line) and len(line) <= 200:
                # An unnumbered instruction ("Solve the following equations.") heading the items below it.
                self.group = Group(head=self.item([line], page), q_prefixed=False, loose=True)
                return True
            return False

        if sub:
            kind, label, rest = sub
            style = self.label_style(kind, label)
            if kind == "letter" and group.sub_style == "letter" and label == "i" and group.last_label == "h":
                style = "letter"
            if style == "roman" and group.sub_style == "letter" and group.last_label in ("h", "u", "w"):
                style = "letter"
            if (
                kind == "upper"
                and group.sub_style == "letter"
                and len(group.last_label) == 1
                and ord(label.lower()) == ord(group.last_label) + 1
            ):
                style = "letter"  # a misprinted capital in the sequence: "(a) (b) (C) (d)"
            head = group.head.joined()
            # A Q-heading is itself a question if it asks one, unless the "?" is a misprint inside an
            # instruction: "Are the sentences right or wrong. ? Rewrite the wrong ones".
            head_is_question = (
                ("?" in head and (head.rstrip().endswith("?") or not INSTRUCTION_WORDS.search(head)))
                if group.q_prefixed
                else bool(head) and not is_instruction(head)
            )
            starts_sub = (
                not head_is_question
                and (group.sub_style is None or group.sub_style == style)
                and not (kind == "upper" and is_instruction(rest) and self.region is not None)
            )
            if kind == "upper" and is_instruction(rest) and self.region is not None:
                # "(A) Choose the correct alternative" inside a model paper: a new section.
                self.close_group()
                self.group = Group(head=self.item([rest], page), q_prefixed=True)
                return True
            if group.answer_mode and not (starts_sub and is_question_like(rest)):
                self.add_answer(group, line)
                return True
            if starts_sub:
                group.sub_style = style
                group.last_label = label
                group.answer_mode = False
                group.subs.append(self.item([rest], page))
                return True
            target = group.subs[-1] if group.subs else group.head
            target.text.append(line)  # options or parts of the current question
            return True

        if RE_ANSWER.match(line):
            group.answer_mode = True
            group.answer_target = group.subs[-1] if group.subs else group.head
            self.add_answer(group, RE_ANSWER.sub("", line, count=1))
            return True
        if group.answer_mode:
            self.add_answer(group, line)
            return True
        target = group.subs[-1] if group.subs else group.head
        if group.loose and not group.subs and len(target.text[-1]) > 250:
            # Lesson prose after a line that only looked like an instruction (an author's note
            # ending in ":"): not a question. Drop it and read the line normally.
            self.group = None
            return False
        target.text[-1] = f"{target.text[-1]} {line}".strip()
        return True


    @staticmethod
    def share_answers(group: Group) -> None:
        """One "Ans. (1) Right (2) Wrong" for a group's sub-questions: each part to its own question."""
        holders = [sub for sub in group.subs if sub.answer]
        if len(group.subs) < 2 or len(holders) != 1:
            return
        text = " ".join(holders[0].answer)
        parts = re.split(rf"(?:^|\s)\(\s*(?:{NUM}|[ivx]{{1,4}}|[a-h])\s*\)\s*", text)
        lead, parts = parts[0].strip(), [part.strip() for part in parts[1:]]
        if len(parts) != len(group.subs) or not all(parts):
            return
        for sub, part in zip(group.subs, parts):
            sub.answer = [f"{lead} {part}".strip() if lead and len(lead) < 60 else part]

    @staticmethod
    def add_answer(group: Group, line: str) -> None:
        target = group.answer_target
        if target is not None and line.strip():
            target.answer.append(line.strip())

    # ----------------------------------------------------------------- map / graph activities

    def start_task(self, line: str, next_line: str, page: int) -> bool:
        """Opens a map or graph activity from a lesson's boxes (outside the exercise)."""
        if self.source_type != "textbook" or self.in_exercise or self.region is not None or not self.lesson_seen:
            return False
        if RE_MAP_BOX.match(line):
            # "Make friends with maps !": the questions below it are about the map printed there.
            self.close_group()
            self.task = self.new_task([], page, kind="map")
            return True
        core = RE_TASK_LABEL.sub("", line)  # "Brazil Transport : Study the transport map ..."
        if not RE_TASK_START.match(core) or not RE_TASK_TOPIC.search(f"{line} {next_line}"):
            return False
        self.close_group()
        self.task = self.new_task([line], page)
        return True

    @staticmethod
    def new_task(prompt: List[str], page: int, kind: str = "") -> Dict[str, Any]:
        return {
            "prompt": prompt,
            "page": page,
            "done": not prompt or bool(re.search(r"[:.?]$", prompt[0])),
            "kind": kind,
            "captions": [],
            "items": [],
            "subs": [],
            "buffer": [],
        }

    def handle_task_line(self, line: str) -> bool:
        """Reads one line of the open activity. False: the activity ended, read the line normally."""
        task = self.task
        if task["kind"] and not (task["prompt"] or task["subs"] or task["buffer"]):
            if RE_TASK_START.match(RE_TASK_LABEL.sub("", line)):
                self.task = None  # the box has its own instruction: start from it
                return False
        if RE_BOX_HEADING.match(line) or RE_EXERCISE.match(line) or q_heading(line) is not None:
            self.finish_task()
            return False
        if RE_CAPTION.match(line):
            task["captions"].append(line)
            return True
        if not task["done"]:
            task["prompt"].append(line)
            task["done"] = bool(re.search(r"[:.?]$", line))
            if len(" ".join(task["prompt"])) > 400:
                self.task = None  # not an activity after all
            return True
        task["buffer"].append(line)
        sentence = " ".join(task["buffer"])
        words = sentence.split()
        capitalised = sum(w[:1].isupper() or w.startswith("(") for w in words)
        if (
            len(task["buffer"]) == 1
            and not re.search(r"[.?!:]$", sentence)
            and len(words) <= 6
            and capitalised >= 0.6 * len(words)
            and not RE_TASK_SUB.match(sentence)
        ):
            task["buffer"] = []
            if not task["subs"]:
                task["items"].append(sentence)  # places or animals to show on the map
            return True
        if sentence.endswith("?") or (re.search(r"[.:]$", sentence) and RE_TASK_SUB.match(sentence)):
            task["buffer"] = []
            if not re.match(r"^answer the (?:following )?questions", sentence, re.I):
                task["subs"].append(sentence.rstrip(":"))
            if len(task["subs"]) >= 8:
                self.finish_task()
            return True
        if re.search(r"[.!]$", sentence) or len(sentence) > 250:
            self.finish_task()  # lesson prose: the activity is over
        return True

    def finish_task(self) -> None:
        task, self.task = self.task, None
        if not task:
            return
        prompt = " ".join(task["prompt"]).strip() or "Study the map and answer the following questions"
        topic = " ".join([prompt, *task["captions"], *task["subs"]])
        kinds = (("map", RE_MAP_WORD), ("graph", RE_GRAPH_WORD))
        kind = next((name for name, pattern in kinds if pattern.search(prompt)), None) or next(
            (name for name, pattern in kinds if pattern.search(topic)), None
        )
        standalone = re.match(r"^(?:show|mark|locate|draw|prepare|construct|plot)\b", prompt, re.I)
        if not kind or not (task["subs"] or standalone):
            return
        text = RE_AXIS_TICKS.sub(" ", prompt).rstrip(" :")
        if task["items"]:
            text = f"{text}: {', '.join(task['items'])}"
        if task["subs"]:
            text += "\n" + "\n".join(f"({index}) {sub}" for index, sub in enumerate(task["subs"], 1))
        before = len(self.questions)
        self.emit(text, task["page"], 0, "", strict=False, activity=True)
        if len(self.questions) > before:
            record = self.questions[-1]
            record["question_type"] = kind  # from the whole activity: "on the basis of figure 9.1"
            record["needs_figure"] = not task["prompt"] or needs_figure(kind, " ".join([text, *task["captions"]]))

    # ----------------------------------------------------------------- main loop

    def handle_heading(self, line: str) -> bool:
        if self.source_type == "guide" and RE_BOARD_PAPER.match(line):
            if self.final_paper or not self.lesson_seen:
                return True  # the paper's running page header, or the front cover's mention
            self.close_group()
            self.close_region()
            # The heading up to its year, without OCR marks around it: "BOARD'S QUESTION PAPER : JULY 2025".
            title = re.sub(r"^\W+", "", line)
            year = re.search(r"^.*?(?:(?:19|20)\d{2}|[१२][०-९]{3})", title)
            self._open_region((year.group(0) if year else title).strip(" |®©°«•>{}"))
            self.origin = "model_paper"
            self.final_paper = True
            return True
        if len(line) > HEADING_MAX_LEN and not RE_MODEL_PAPER.search(line[:HEADING_MAX_LEN]):
            return False
        model_heading = RE_MODEL_PAPER.search(line) and not RE_TOP_NUM.match(line) and not re.match(r"^\W*note\b", line, re.I)
        if model_heading and self.source_type == "guide" and not RE_MODEL_PAPER.match(re.sub(r"^\W+", "", line)):
            model_heading = False  # "(बोर्डाची नमुना कृतिपत्रिका)" tagging a question inside a lesson
        if model_heading:
            self.close_group()
            if self.source_type == "question_paper":
                if self.region and not self.region.sections:
                    self.region.title = line
                    return True
            elif self.source_type == "textbook":
                return False
            self.close_region()
            self._open_region(line)
            self.origin = "model_paper"
            return True
        if RE_INSTRUCTIONS.match(line) and self.region is not None:
            self.close_group()
            self.collect_instructions = True
            return True
        if self.region is not None:
            return False
        if self.source_type == "textbook" and RE_ANSWER_KEY.match(line) and self.lesson_seen and not line[:1].islower():
            self.close_group()
            self.finish_lesson()
            self.done = True
            return True
        if self.source_type == "textbook" and self.in_exercise and RE_EXERCISE_END.match(line):
            self.close_group()
            self.in_exercise = False
            return False
        if RE_EXERCISE.match(line):
            self.close_group()
            self.last_top = 0
            self.in_exercise = True
            if self.source_type == "guide":
                self.origin = "textbook"
            return True
        if self.source_type == "guide" and RE_GUIDE_NOTES.match(line):
            self.close_group()
            self.last_top = 0
            self.origin = "notes"  # until the next question heading, section or lesson
            return True
        if self.source_type == "guide" and (RE_ADDITIONAL.search(line) or RE_GUIDE_SECTION.match(line)):
            self.close_group()
            self.last_top = 0
            self.origin = "guide"
            return True
        return False

    def handle_region_meta(self, line: str) -> bool:
        if self.region is None:
            return False
        consumed = False
        time = RE_TIME.search(line)
        if time and not self.region.duration_minutes:
            value = float(time.group(1).translate(DEV_DIGITS).replace("½", ".5").replace(" ", ""))
            unit = time.group(2).lower()
            self.region.duration_minutes = int(value * 60) if unit.startswith(("h", "त")) else int(value)
            consumed = True
        marks = RE_TOTAL_MARKS.search(line)
        if marks and not self.region.total_marks and not self.region.sections:
            self.region.total_marks = to_int(marks.group(1))
            consumed = True
        if consumed:
            return True
        if self.collect_instructions:
            if RE_PAPER_HEADER_META.match(line):
                return True
            if q_heading(line) is not None or RE_SECTION_HEAD.match(line):
                self.collect_instructions = False
                return False
            text = re.sub(rf"^\(?{NUM}\s*[.)]\s*", "", line).strip()
            if text and len(self.region.general_instructions) < 10:
                self.region.general_instructions.append(text)
            return True
        return False

    @staticmethod
    def split_inline_items(line: str) -> List[str]:
        """'(1) x + y = 6 (2) x - y = 4' -> one line per item (numbers must run in order)."""
        match = re.match(rf"^(\d?\s*\.?\s*)\(\s*({NUM})\s*\)", line)
        if not match:
            return [line]
        parts, start, number = [], 0, to_int(match.group(2))
        while True:
            following = re.search(rf"\s\(\s*{number + 1}\s*\)\s", line[start + 1:])
            if not following:
                break
            cut = start + 1 + following.start()
            parts.append(line[start:cut].strip())
            start, number = cut + 1, number + 1
        parts.append(line[start:].strip())
        return parts

    def parse(
        self,
        pages: List[Tuple[int, str]],
        lessons: Optional[Dict[str, str]] = None,
        page_lessons: Optional[Dict[int, Tuple[str, str]]] = None,
        contents_pages: bool = False,
    ) -> Dict[str, Any]:
        toc_pages = self.read_toc(pages) if self.source_type != "question_paper" else set()
        if lessons:
            # The subject's textbook lessons fill in contents entries that OCR lost or garbled; an entry
            # close to the textbook's title is kept, as it matches the guide's own headings exactly.
            own = self.toc
            self.toc = {}
            for number, title in lessons.items():
                mine = own.get(number, "")
                close = mine and "�" not in mine and SequenceMatcher(None, norm_title(mine), norm_title(title)).ratio() >= 0.7
                # A guide in another script than the textbook's titles: its own contents title is kept.
                other_script = bool(mine) and bool(re.search(r"[ऀ-ॿ]", mine)) != bool(re.search(r"[ऀ-ॿ]", title))
                self.toc[number] = mine if close or other_script else title
        if contents_pages and not page_lessons:
            page_lessons = self.pages_from_contents(pages)
        for page, text in pages:
            if page in toc_pages or self.done:
                continue
            known = (page_lessons or {}).get(page)
            if known and known[0] != self.lesson_number and not self.final_paper:
                self.finish_task()
                self.begin_lesson(*known)  # the lesson this page belongs to, from the same book in English
            position = 0
            lines = [part for raw in text.splitlines() for part in self.split_inline_items(clean(raw))]
            for index, line in enumerate(lines):
                if self.done:
                    break
                if not line or RE_PAGE_NUMBER.match(line):
                    continue
                if self.language == "en":
                    line = line.replace("ः", ":")  # Balbharati's English books print the ratio colon as a visarga
                labels = RE_FIGURE_LABELS.match(line)
                if labels and self.last_top and to_int(labels.group(1)) == self.last_top + 1:
                    line = line[labels.end():]
                if RE_END_STARS.match(line):
                    rest = lines[index + 1:]
                    if self.source_type == "textbook" and self.in_exercise and all(not l or RE_PAGE_NUMBER.match(l) for l in rest):
                        self.close_group()
                        self.in_exercise = False
                    continue
                if RE_STAR.fullmatch(line):
                    self.pending_star = True  # the star belongs to the question below it
                    continue
                position += 1
                lesson = (
                    self.lesson_start(line, position)
                    if self.source_type != "question_paper" and not page_lessons and not self.final_paper
                    else None
                )
                if lesson:
                    self.finish_task()
                    self.begin_lesson(*lesson)
                    continue
                if self.task and self.handle_task_line(line):
                    continue
                if self.start_task(line, lines[index + 1] if index + 1 < len(lines) else "", page):
                    continue
                if self.handle_heading(line) or self.handle_region_meta(line):
                    continue
                if self.collecting():
                    self.handle_item_line(line, page)
        self.finish_task()
        self.close_group()
        self.finish_lesson()
        if self.source_type in ("guide", "question_paper"):
            for region in self.regions:
                region_questions = [
                    question
                    for question in self.questions
                    if question.get("origin") == "model_paper"
                    and question.get("lesson_title") == region.title
                ]
                region.reading_materials = extract_reading_materials(region_questions)
            self.questions = [
                question
                for question in self.questions
                if not extract_reading_materials([question])
            ]
        return {
            "questions": self.questions,
            "model_papers": [
                {
                    "title": region.title,
                    "total_marks": region.total_marks,
                    "duration_minutes": region.duration_minutes,
                    "general_instructions": region.general_instructions,
                    "sections": region.sections,
                    "reading_materials": region.reading_materials,
                }
                for region in self.regions
                if region.sections
            ],
        }


def parse_document(
    pages: List[Tuple[int, str]],
    source_type: str,
    language: str,
    lessons: Optional[Dict[str, str]] = None,
    page_lessons: Optional[Dict[int, Tuple[str, str]]] = None,
) -> Dict[str, Any]:
    """Parse page texts [(page_number, text), ...] into questions and model-paper layouts.

    `lessons` (lesson number -> title, in order) replaces the document's own contents page.
    `page_lessons` (page -> (lesson number, title)) sets each page's lesson directly, for a textbook
    whose headings can't be read but whose pages match another edition's.
    """
    pages = sorted(pages)
    result = DocumentParser(source_type, language).parse(pages, lessons, page_lessons)
    if source_type == "guide" and page_lessons is None:
        # A scanned guide's chapter headings may be pictures: also split it by the contents' start
        # pages, and use that reading only if it finds more lessons.
        by_pages = DocumentParser(source_type, language).parse(pages, lessons, None, contents_pages=True)

        def lessons_found(parsed: Dict[str, Any]) -> Tuple[int, int]:
            # The book's real lessons found, then fewer lessons that aren't in the book.
            found = {q["lesson_number"] for q in parsed["questions"] if q["lesson_number"]}
            real = found & set(lessons) if lessons else found
            return len(real), -len(found - real)

        if lessons_found(by_pages) > lessons_found(result):
            result = by_pages
    return result
