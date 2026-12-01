import unittest

from backend.bank import group_by_lesson
from backend.lessons import LessonMatcher, lesson_texts


class LessonMatcherTests(unittest.TestCase):
    def test_question_goes_to_the_matching_lesson(self):
        matcher = LessonMatcher(
            [
                ("1", "Field Visit", "A field visit needs a notebook, camera, map and questionnaire."),
                ("5", "Probability", "A coin is tossed. The sample space of tossing two coins has four outcomes."),
            ]
        )
        self.assertEqual(matcher.match("Two coins are tossed. Write the sample space."), ("5", "Probability"))
        self.assertEqual(matcher.match("What items will you take with you for a field visit?"), ("1", "Field Visit"))
        self.assertIsNone(matcher.match("Hello there"))

    def test_lesson_texts_split_pages_at_each_exercise(self):
        questions = [
            {"lesson_number": "1", "lesson_title": "A", "page": 3, "seq": 3000, "text": "q1"},
            {"lesson_number": "2", "lesson_title": "B", "page": 6, "seq": 6000, "text": "q2"},
        ]
        pages = {1: "alpha", 2: "beta", 3: "gamma", 4: "delta", 5: "epsilon", 6: "zeta"}
        lessons = lesson_texts(questions, pages)
        self.assertIn("alpha", lessons[0][2])
        self.assertNotIn("delta", lessons[0][2])
        self.assertIn("delta", lessons[1][2])


class GroupingTests(unittest.TestCase):
    def test_parts_and_lesson_order(self):
        base = {"difficulty": "easy", "marks": 0, "question_type": "short_answer"}
        questions = [
            {**base, "question_id": "p", "text": "pyq", "lesson_number": "1.10", "lesson_title": "Ten", "seq": 1, "source_type": "question_paper", "origin": "model_paper"},
            {**base, "question_id": "t", "text": "tb", "lesson_number": "1.5", "lesson_title": "Five", "seq": 5000, "source_type": "textbook", "origin": "textbook"},
            {**base, "question_id": "g", "text": "guide", "lesson_number": "1.5", "lesson_title": "Five", "seq": 6000, "source_type": "guide", "origin": "guide"},
        ]
        lessons = group_by_lesson(questions)
        self.assertEqual([lesson["lesson_number"] for lesson in lessons], ["1.5", "1.10"])
        self.assertEqual([q["id"] for q in lessons[0]["textbook"]], ["t"])
        self.assertEqual([q["id"] for q in lessons[0]["guide"]], ["g"])
        self.assertEqual([q["id"] for q in lessons[1]["pyq"]], ["p"])


class PaperTypeTests(unittest.TestCase):
    def test_marks_and_time(self):
        from backend.bank import paper_spec

        self.assertEqual((paper_spec("class_test", "Geography")["marks"], paper_spec("class_test", "Geography")["minutes"]), (20, 60))
        self.assertEqual(paper_spec("unit_test_1", "English")["marks"], 40)
        self.assertEqual((paper_spec("midterm", "Science and Technology Part 1")["marks"], paper_spec("midterm", "Science and Technology Part 1")["minutes"]), (40, 120))
        self.assertEqual((paper_spec("full_portion", "Marathi")["marks"], paper_spec("full_portion", "Marathi")["minutes"]), (80, 180))
        self.assertEqual(paper_spec("unit_test_2", "Hindi")["marks"], 40)
        self.assertEqual(paper_spec("full_portion", "Geography")["pages"], 4)
        self.assertEqual(paper_spec("full_portion", "English")["pages"], 8)
        self.assertEqual(paper_spec("class_test", "Geography")["pages"], 2)

    def test_selection_adds_up_to_the_marks(self):
        import random

        from backend.bank import select_by_marks

        questions = [
            {"question_id": f"{d}{i}", "difficulty": d, "marks": m, "text": "q"}
            for d, m, n in (("easy", 1, 30), ("medium", 2, 30), ("hard", 4, 30))
            for i in range(n)
        ]
        for total in (20, 40, 80):
            chosen = select_by_marks(questions, total, {"easy": 30, "medium": 50, "hard": 20}, random.Random(total))
            self.assertEqual(sum(q["marks"] for q in chosen), total)
            self.assertEqual(len({q["question_id"] for q in chosen}), len(chosen))
        with self.assertRaises(ValueError):
            select_by_marks(questions[:3], 40, {"easy": 100, "medium": 0, "hard": 0})


class PageLessonTests(unittest.TestCase):
    def test_pages_follow_lesson_order(self):
        matcher = LessonMatcher(
            [
                ("1", "Climate", "rainfall monsoon temperature climate winds"),
                ("2", "Population", "population density census literacy sex ratio"),
                ("3", "Tourism", "tourism transport roads railways airports"),
            ]
        )
        pages = [
            (1, "monsoon rainfall in india"),
            (2, "temperature and winds"),
            (3, "population census literacy"),
            (4, "rainfall"),  # a stray word: still in lesson 2, lessons do not go back
            (5, "density sex ratio"),
            (6, "railways roads airports tourism"),
        ]
        mapping = matcher.page_lessons(pages)
        self.assertEqual([mapping[p][0] for p, _ in pages], ["1", "1", "2", "2", "2", "3"])


class NearCopyTests(unittest.TestCase):
    def test_a_paper_has_no_near_copies(self):
        import random

        from backend.bank import select_by_marks

        questions = [
            {"question_id": "a", "difficulty": "easy", "marks": 1, "text": "There are 40 cards in a bag. One card is drawn. Find the probability."},
            {"question_id": "b", "difficulty": "easy", "marks": 1, "text": "There are 40 cards in a bag. One card is drawn at random. Find the probability."},
        ] + [
            {"question_id": f"q{i}", "difficulty": "easy", "marks": 1, "text": f"Question number {i} about topic {i * 7} and idea {i * 13}"}
            for i in range(30)
        ]
        chosen = select_by_marks(questions, 20, {"easy": 100, "medium": 0, "hard": 0}, random.Random(1))
        ids = {q["question_id"] for q in chosen}
        self.assertFalse({"a", "b"} <= ids)
