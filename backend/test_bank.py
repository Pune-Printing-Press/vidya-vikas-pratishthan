import random
import unittest

from backend import bank


def q(qid, difficulty="easy", text=None, **extra):
    return {
        "question_id": qid,
        "text": text or f"Question {qid}",
        "difficulty": difficulty,
        "origin": "textbook",
        "lesson_number": "1",
        "lesson_title": "Lesson",
        "seq": 0,
        **extra,
    }


class BankTests(unittest.TestCase):
    def test_text_key_ignores_numbering_case_and_devanagari_digits(self):
        self.assertEqual(bank.text_key("1. What is Force?"), bank.text_key("what is force"))
        self.assertEqual(bank.text_key("(a) Define work."), bank.text_key("Define work"))
        self.assertEqual(bank.text_key("२ + ३ = ?"), bank.text_key("2 + 3 = ?"))

    def test_answer_matcher_returns_exact_answer_and_rejects_weak_match(self):
        guide = [
            {
                "text": "What is the difference between mass and weight?",
                "text_key": bank.text_key("What is the difference between mass and weight?"),
                "answer": "Mass is matter; weight is force.",
                "lesson_number": "1",
            },
            {
                "text": "What is the difference between speed and velocity?",
                "answer": "Wrong but nearby answer.",
                "lesson_number": "1",
            },
        ]
        matcher = bank.AnswerMatcher(guide)
        exact = {
            "text": "What is the difference between mass and weight?",
            "text_key": bank.text_key("What is the difference between mass and weight?"),
            "lesson_number": "1",
        }
        self.assertEqual(matcher.find(exact), "Mass is matter; weight is force.")

        weak = {"text": "Explain gravity and universal force", "lesson_number": "1"}
        self.assertEqual(matcher.find(weak), "")

    def test_group_by_lesson_orders_numerically_and_splits_origins(self):
        questions = [
            q("a", lesson_number="10", lesson_title="Ten", seq=1),
            q("b", lesson_number="२", lesson_title="Two", seq=2, origin="guide"),
            q("c", lesson_number="2", lesson_title="Two", seq=3),
        ]
        for item in questions:
            item["lesson_key"] = bank.lesson_key(item["lesson_number"], item["lesson_title"])
        lessons = bank.group_by_lesson(questions)
        self.assertEqual([l["lesson_title"] for l in lessons], ["Two", "Ten"])
        self.assertEqual([x["id"] for x in lessons[0]["textbook"]], ["c"])
        self.assertEqual([x["id"] for x in lessons[0]["guide"]], ["b"])

    def test_separate_keeps_each_book_in_its_own_list(self):
        same = "What is gravity?"
        questions = [
            q("t1", text=same, source_type="textbook", origin="textbook"),
            q("t2", text=same, source_type="textbook", origin="textbook"),  # same book twice: kept once
            q("g1", text=same, source_type="guide", origin="guide"),  # also in the guide: kept
            q("r1", text="Reprinted exercise", source_type="guide", origin="textbook"),
            q("p1", text=same, source_type="question_paper", origin="model_paper"),
            q("b1", text="Board paper question", source_type="guide", origin="model_paper"),
        ]
        self.assertEqual([x["question_id"] for x in bank.separate(questions)], ["t1", "g1", "p1", "b1"])
        self.assertEqual([bank.bank_part(x) for x in questions], ["textbook", "textbook", "guide", "reprint", "pyq", "guide"])

    def test_medium_parity_compares_each_lesson_across_mediums(self):
        def book(qid, language, lesson, part="textbook"):
            return q(qid, text=qid, language=language, lesson_number=lesson, source_type=part, origin=part)

        questions = [
            book("e1", "en", "1"), book("e2", "en", "1"), book("m1", "mr", "१"), book("m2", "mr", "१"),
            book("e3", "en", "2"),  # lesson 2 was lost in the Marathi edition
            book("g1", "en", "1", "guide"),
        ]
        textbook, guide = bank.medium_parity(questions, {"textbook": {"mr", "en"}, "guide": {"en"}})
        self.assertEqual(textbook["mediums"], ["en", "mr"])
        self.assertEqual([(l["lesson_number"], l["counts"], l["matched"]) for l in textbook["lessons"]], [
            ("1", {"en": 2, "mr": 2}, True),
            ("2", {"en": 1, "mr": 0}, False),
        ])
        self.assertEqual((textbook["totals"], textbook["mismatched_lessons"], textbook["matched"]), ({"en": 3, "mr": 2}, 1, False))
        self.assertEqual(textbook["missing_lessons"], [])
        gap = bank.medium_parity([book("x", "en", "1"), book("y", "mr", "1"), book("z", "en", "3"), book("w", "mr", "3")], {"textbook": ["en", "mr"]})
        self.assertEqual((gap[0]["mismatched_lessons"], gap[0]["missing_lessons"], gap[0]["matched"]), (0, ["2"], False))
        # Only one medium has a guide: nothing to compare yet.
        self.assertEqual((guide["compared"], guide["matched"], guide["totals"]), (False, False, {"en": 1}))

    def test_language_subjects_are_not_compared_across_mediums(self):
        self.assertTrue(bank.compares_mediums("Science and Technology Part 1"))
        self.assertFalse(bank.compares_mediums("Marathi (H.L)"))
        self.assertFalse(bank.compares_mediums("English"))

    def test_select_questions_honours_counts_and_reports_shortages(self):
        pool = [q(f"e{i}", "easy") for i in range(5)] + [q(f"m{i}", "medium") for i in range(2)]
        picked = bank.select_questions(pool, {"easy": 3, "medium": 2, "hard": 0}, random.Random(1))
        self.assertEqual(bank.difficulty_counts(picked), {"easy": 3, "medium": 2, "hard": 0})
        with self.assertRaisesRegex(ValueError, "Difficult: 1 requested, 0 available"):
            bank.select_questions(pool, {"easy": 1, "medium": 0, "hard": 1})

    def test_pattern_sections_match_type_then_marks_and_renumber(self):
        pattern = {
            "sections": [
                {"title": "Q.1 (A) Choose the correct alternative.", "question_type": "mcq", "question_count": 2, "marks_per_question": 1},
                {"title": "Q.2 Fill in the blanks", "question_type": "fill_in_the_blank", "question_count": 2, "marks_per_question": 1},
                {"title": "Q.3 Answer the following", "question_type": "short_answer", "question_count": 2, "marks_per_question": 2},
                {"title": "Q.4 Answer in detail", "question_type": "long_answer", "question_count": 1, "marks_per_question": 5},
            ]
        }
        selected = [
            q("m1", "easy", question_type="mcq"),
            q("m2", "easy", question_type="mcq"),
            q("m3", "easy", question_type="mcq"),  # no room left among MCQs: goes by marks
            q("s1", "medium", question_type="short_answer"),
            q("l1", "hard", question_type="long_answer"),
        ]
        sections = bank.pattern_sections(selected, pattern)
        self.assertEqual(
            [(s["title"], [x["id"] for x in s["questions"]]) for s in sections],
            [
                ("Q.1 (A) Choose the correct alternative.", ["m1", "m2"]),
                ("Q.2 Fill in the blanks", ["m3"]),
                ("Q.3 Answer the following", ["s1"]),
                ("Q.4 Answer in detail", ["l1"]),
            ],
        )
        self.assertEqual(bank.total_marks(sections), 1 + 1 + 1 + 2 + 5)
        marathi = bank.pattern_sections(selected[:1], pattern, "mr")
        self.assertEqual(marathi[0]["title"], "Q.1 (A) Choose the correct alternative.")

    def test_language_sections_use_maharashtra_80_mark_format(self):
        selected = [q(f"q{i}", difficulty=("easy", "medium", "hard")[i % 3]) for i in range(8)]
        english = bank.language_sections(selected, "en", "English (H.L)")
        self.assertEqual(
            [section["title"] for section in english],
            [
                "SECTION I: PROSE",
                "SECTION II: POETRY",
                "SECTION III: WRITING SKILLS",
                "SECTION IV: LITERARY GENRE - NOVEL",
            ],
        )
        marathi = bank.language_sections(selected, "mr", "Marathi (H.L)")
        self.assertEqual([section["title"] for section in marathi[:5]], [
            "विभाग I: गद्य उतारा",
            "विभाग II: व्याकरण आणि भाषा",
            "विभाग III: कविता",
            "विभाग IV: निबंधलेखन",
            "विभाग V: पत्रलेखन",
        ])

    def test_language_paper_starts_with_unseen_passage_and_poem_sections(self):
        uploaded = [{"kind": "passage", "title": "Uploaded passage", "text": "A suitable uploaded passage. " * 8}]
        sections = bank.language_sections([], "en", "English (H.L)", uploaded)

        self.assertEqual([section["title"] for section in sections[:2]], [
            "SECTION I: UNSEEN PASSAGE",
            "SECTION II: POETRY",
        ])
        self.assertEqual(sections[0]["stimulus"], uploaded[0]["text"].strip())
        self.assertEqual([bank.total_marks([section]) for section in sections], [10, 10])
        self.assertEqual(sections[0]["stimulus_source"], "uploaded")
        self.assertEqual(sections[1]["stimulus_source"], "original")

    def test_prepending_language_content_renumbers_uploaded_question_sections(self):
        sections = bank.prepend_language_content(
            [{"title": "Q.1 (A) Choose the correct option", "questions": []}],
            "en",
        )

        self.assertEqual(sections[0]["title"], "SECTION I: UNSEEN PASSAGE")
        self.assertEqual(sections[1]["title"], "SECTION II: POETRY")
        self.assertEqual(sections[2]["title"], "Q.3 (A) Choose the correct option")

    def test_reading_sections_are_removed_from_pattern_before_content_is_added(self):
        pattern = {
            "sections": [
                {"title": "Q.1 Read the following passage", "instructions": "", "question_count": 1},
                {"title": "Q.2 Read the following poem", "instructions": "", "question_count": 1},
                {"title": "Q.3 Grammar", "instructions": "", "question_count": 2},
            ]
        }

        filtered = bank.without_reading_sections(pattern)

        self.assertEqual([section["title"] for section in filtered["sections"]], ["Q.3 Grammar"])
        self.assertEqual(len(pattern["sections"]), 3)

    def test_apply_translation_keeps_untranslated_text(self):
        paper = {
            "title": "Paper",
            "general_instructions": ["All compulsory"],
            "sections": [{"title": "A", "instructions": "Answer", "stimulus_title": "Original title", "stimulus": "Original passage", "questions": [{"id": "1", "text": "One", "marks": 1}, {"id": "2", "text": "Two", "marks": 1}]}],
        }
        translated = {"title": "प्रश्नपत्रिका", "general_instructions": [], "sections": [{"title": "विभाग अ", "instructions": "", "stimulus_title": "अनुवादित शीर्षक", "stimulus": "अनुवादित उतारा", "questions": [{"id": "1", "text": "एक"}]}]}
        result = bank.apply_translation(paper, translated)
        self.assertEqual(result["title"], "प्रश्नपत्रिका")
        self.assertEqual(result["general_instructions"], ["All compulsory"])
        self.assertEqual([x["text"] for x in result["sections"][0]["questions"]], ["एक", "Two"])
        self.assertEqual(result["sections"][0]["instructions"], "Answer")
        self.assertEqual(result["sections"][0]["stimulus_title"], "अनुवादित शीर्षक")
        self.assertEqual(result["sections"][0]["stimulus"], "अनुवादित उतारा")

    def test_pattern_sections_never_overfill_model_paper_slots(self):
        pattern = {
            "sections": [
                {"title": "Q.1", "question_type": "mcq", "question_count": 1, "marks_per_question": 1},
                {"title": "Q.2", "question_type": "short_answer", "question_count": 1, "marks_per_question": 2},
            ]
        }
        selected = [
            q("m1", "easy", question_type="mcq"),
            q("m2", "easy", question_type="mcq"),
            q("s1", "medium", question_type="short_answer"),
            q("s2", "medium", question_type="short_answer"),
        ]
        sections = bank.pattern_sections(selected, pattern)
        self.assertEqual([len(section["questions"]) for section in sections], [1, 1, 2])
        self.assertEqual([x["id"] for x in sections[-1]["questions"]], ["m2", "s2"])
        self.assertEqual(bank.total_marks(sections), 6)


if __name__ == "__main__":
    unittest.main()
