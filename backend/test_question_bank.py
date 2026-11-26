import unittest

from backend.question_bank import extract_questions


class ExtractQuestionsTests(unittest.TestCase):
    def test_keeps_wrapped_lines_with_their_numbered_question(self):
        text = "1. Find the roots of\n   x^2 - 5x + 6 = 0.\n\n2) Solve 2x = 8."

        self.assertEqual(
            extract_questions(text),
            ["1. Find the roots of x^2 - 5x + 6 = 0.", "2) Solve 2x = 8."],
        )

    def test_recognizes_devanagari_question_numbers(self):
        self.assertEqual(
            extract_questions("१. एक समीकरण सोडवा.\n२. उत्तर शोधा."),
            ["१. एक समीकरण सोडवा.", "२. उत्तर शोधा."],
        )

    def test_ignores_page_text_before_first_question_marker(self):
        self.assertEqual(
            extract_questions("Exercise 1.1\nSolve the following:\n1. 3x = 9."),
            ["1. 3x = 9."],
        )


if __name__ == "__main__":
    unittest.main()
