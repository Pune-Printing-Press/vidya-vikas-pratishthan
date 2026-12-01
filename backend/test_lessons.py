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
