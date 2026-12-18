import unittest
from unittest.mock import patch

import mongomock
from fastapi.testclient import TestClient

from backend import main
from backend.test_parser import GUIDE_EN, TEXTBOOK_EN


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.mongo = mongomock.MongoClient()
        for p in (patch.object(main, "mongo_client", self.mongo), patch.object(main, "_indexes_ready", False)):
            p.start()
            self.addCleanup(p.stop)
        self.client = TestClient(main.app)
        self.db = self.mongo[main.mongodb_database]

    def upload(self, pages, source_type="textbook", subject="Science 1", language="en", batch=2, grade=None):
        source = self.client.post(
            "/api/sources",
            json={
                "board": "SSC",
                "subject": subject,
                "language": language,
                "source_type": source_type,
                "file_name": f"{source_type}.pdf",
                "total_pages": len(pages),
                **({"grade": grade} if grade else {}),
            },
        ).json()
        for start in range(0, len(pages), batch):
            response = self.client.post(
                f"/api/sources/{source['source_id']}/pages",
                json={"pages": [{"page": page, "text": text} for page, text in pages[start : start + batch]]},
            )
            self.assertEqual(response.status_code, 200, response.text)
        done = self.client.post(f"/api/sources/{source['source_id']}/complete")
        self.assertEqual(done.status_code, 200, done.text)
        return done.json()

    def test_textbook_upload_builds_lesson_wise_bank(self):
        source = self.upload(TEXTBOOK_EN)
        self.assertEqual(source["status"], "ready")
        self.assertGreater(source["question_count"], 5)

        bank = self.client.get(f"/api/sources/{source['source_id']}/question-bank").json()
        self.assertEqual([l["lesson_title"] for l in bank["lessons"]], ["Gravitation", "Periodic Classification of Elements"])
        self.assertTrue(all(not l["guide"] for l in bank["lessons"]))
        self.assertEqual(self.client.get("/api/subjects", params={"board": "SSC"}).json()["subjects"], ["Science 1"])

    def test_resending_pages_and_reparsing_does_not_duplicate(self):
        source = self.upload(TEXTBOOK_EN)
        count = source["question_count"]
        self.client.post(f"/api/sources/{source['source_id']}/pages", json={"pages": [{"page": 3, "text": TEXTBOOK_EN[2][1]}]})
        again = self.client.post(f"/api/sources/{source['source_id']}/complete").json()
        self.assertEqual(again["question_count"], count)
        self.assertEqual(self.db["questions"].count_documents({}), count)
        self.assertEqual(self.db["source_pages"].count_documents({}), len(TEXTBOOK_EN))

    def test_guide_lists_only_its_own_questions_and_keeps_reprints_for_answers(self):
        source = self.upload(GUIDE_EN, source_type="guide")
        self.assertEqual(source["model_paper_count"], 1)
        upload = self.client.get(f"/api/sources/{source['source_id']}/question-bank").json()
        gravitation = next(l for l in upload["lessons"] if l["lesson_title"] == "Gravitation")
        self.assertEqual(len(gravitation["textbook"]), 0)
        self.assertEqual(len(gravitation["guide"]), 2)
        self.assertEqual(upload["reprinted"], 2)
        # The subject's textbook list stays empty until the textbook itself is uploaded.
        subject = self.client.get("/api/question-bank", params={"board": "SSC", "subject": "Science 1", "language": "en"}).json()
        self.assertEqual(sum(len(l["textbook"]) for l in subject["lessons"]), 0)
        self.assertEqual(self.db["questions"].count_documents({"source_type": "guide", "origin": "textbook", "answer": {"$ne": ""}}), 2)

    def test_question_in_both_books_is_listed_in_both_whatever_the_upload_order(self):
        textbook = [(1, "1. Gravitation\nExercise\n1. Define free fall.\n2. Define escape velocity.")]
        guide = [(1, "Chapter 1 Gravitation\nAdditional Questions\n1. Define free fall.\nAns. Falling under gravity only.\n2. Define inertia.\nAns. Resistance to change.")]
        for order in (((textbook, "textbook"), (guide, "guide")), ((guide, "guide"), (textbook, "textbook"))):
            with self.subTest(first=order[0][1]):
                self.db["questions"].delete_many({})
                self.db["sources"].delete_many({})
                for pages, source_type in order:
                    self.upload(pages, source_type=source_type)
                bank = self.client.get("/api/question-bank", params={"board": "SSC", "subject": "Science 1", "language": "en"}).json()
                (lesson,) = bank["lessons"]
                self.assertEqual([q["text"] for q in lesson["textbook"]], ["Define free fall.", "Define escape velocity."])
                self.assertEqual([q["text"] for q in lesson["guide"]], ["Define free fall.", "Define inertia."])

    def test_paper_follows_counts_and_model_paper_then_saves_marathi(self):
        self.upload(TEXTBOOK_EN)
        self.upload(GUIDE_EN, source_type="guide")
        stats = self.client.get("/api/question-bank", params={"board": "SSC", "subject": "science 1", "language": "en"}).json()
        self.assertEqual(stats["model_paper"]["title"], "Model Question Paper 1")

        response = self.client.post("/api/papers", json={"board": "SSC", "subject": "Science 1", "easy": 3, "medium": 2, "hard": 1})
        self.assertEqual(response.status_code, 200, response.text)
        paper = response.json()
        questions = [q for s in paper["sections"] for q in s["questions"]]
        self.assertEqual(sorted(q["difficulty"] for q in questions), ["easy"] * 3 + ["hard"] + ["medium"] * 2)
        self.assertTrue(all(s["title"] for s in paper["sections"]))
        self.assertEqual(paper["duration_minutes"], 120)
        self.assertEqual(paper["general_instructions"][0], "All questions are compulsory.")
        self.assertEqual(paper["total_marks"], sum(q["marks"] for q in questions))

        too_many = self.client.post("/api/papers", json={"board": "SSC", "subject": "Science 1", "hard": 50})
        self.assertEqual(too_many.status_code, 422)
        self.assertIn("Difficult: 50 requested", too_many.json()["detail"])

        translation = {
            "title": "प्रश्नपत्रिका",
            "general_instructions": ["सर्व प्रश्न सोडवा."],
            "sections": [
                {"title": f"प्र.{i}", "instructions": "", "questions": [{"id": q["id"], "text": "मराठी " + q["text"]} for q in s["questions"]]}
                for i, s in enumerate(paper["sections"], 1)
            ],
        }
        saved = self.client.put(f"/api/papers/{paper['paper_id']}/translations/mr", json=translation).json()
        marathi = saved["translations"]["mr"]
        self.assertEqual(marathi["title"], "प्रश्नपत्रिका")
        self.assertTrue(all(q["text"].startswith("मराठी ") for s in marathi["sections"] for q in s["questions"]))
        self.assertTrue(self.client.get("/api/papers").json()["papers"][0]["has_marathi"])

    def test_paper_without_model_paper_groups_by_difficulty(self):
        self.upload(TEXTBOOK_EN)
        paper = self.client.post("/api/papers", json={"board": "SSC", "subject": "Science 1", "easy": 1, "medium": 1, "hard": 1}).json()
        self.assertEqual([s["title"] for s in paper["sections"]], ["Section A", "Section B", "Section C"])
        self.assertIn("No model question paper", paper["note"])

    def test_english_subject_does_not_use_model_paper_format(self):
        source = self.upload(TEXTBOOK_EN, subject="English")
        paper = self.client.post(
            "/api/papers",
            json={"board": "SSC", "subject": "English", "easy": 1, "medium": 1, "hard": 1},
        ).json()
        self.assertEqual([s["title"] for s in paper["sections"]], ["Section A", "Section B", "Section C"])
        self.assertIn("No model question paper", paper["note"])

    def test_80_mark_language_paper_reserves_marks_for_unseen_passage_and_poem(self):
        self.db["questions"].insert_many(
            [
                {
                    "question_id": f"english-{index}",
                    "board": "SSC",
                    "subject": "English",
                    "subject_key": "english",
                    "language": "en",
                    "source_type": "textbook",
                    "origin": "textbook",
                    "lesson_number": "1",
                    "lesson_title": "Lesson 1",
                    "question_type": "short_answer",
                    "difficulty": "medium",
                    "marks": 2,
                    "text": f"Explain a unique idea from lesson number {index}.",
                    "needs_figure": False,
                    "answer": "",
                    "seq": index,
                }
                for index in range(30)
            ]
        )

        response = self.client.post(
            "/api/papers",
            json={
                "board": "SSC",
                "subject": "English",
                "paper_type": "full_portion",
                "easy": 0,
                "medium": 100,
                "hard": 0,
            },
        )

        self.assertEqual(response.status_code, 200, response.text)
        paper = response.json()
        self.assertEqual(paper["total_marks"], 80)
        self.assertEqual([section["title"] for section in paper["sections"][:2]], [
            "SECTION I: UNSEEN PASSAGE",
            "SECTION II: POETRY",
        ])
        self.assertEqual([paper["sections"][0]["stimulus_source"], paper["sections"][1]["stimulus_source"]], [
            "original",
            "original",
        ])
        self.assertEqual(sum(question["marks"] for section in paper["sections"] for question in section["questions"]), 80)

    def test_medium_check_compares_english_and_marathi_editions_lesson_by_lesson(self):
        self.upload(TEXTBOOK_EN, language="en")
        self.upload(TEXTBOOK_EN, language="mr")
        self.upload(TEXTBOOK_EN, subject="Marathi", language="mr")  # a language subject: never compared
        report = self.client.get("/api/medium-check", params={"board": "SSC"}).json()
        self.assertEqual([s["subject"] for s in report["subjects"]], ["Science 1"])
        textbook = report["subjects"][0]["parts"][0]
        self.assertEqual((textbook["part"], textbook["mediums"], textbook["matched"]), ("textbook", ["en", "mr"], True))
        self.assertEqual(len(textbook["books"]), 2)

        # The Marathi edition loses its second lesson: that lesson is reported, the first still matches.
        mr_source = next(b for b in textbook["books"] if b["language"] == "mr")
        lost = self.db["questions"].find_one({"source_id": mr_source["source_id"], "lesson_number": "2"})
        self.client.delete(f"/api/questions/{lost['question_id']}")
        textbook = self.client.get("/api/medium-check", params={"board": "SSC", "subject": "science 1"}).json()["subjects"][0]["parts"][0]
        self.assertEqual(textbook["mismatched_lessons"], 1)
        self.assertEqual([l["matched"] for l in textbook["lessons"]], [True, False])
        self.assertEqual(textbook["totals"]["en"] - textbook["totals"]["mr"], 1)

    def test_grades_are_kept_apart_and_old_uploads_count_as_std_10(self):
        std10 = self.upload(TEXTBOOK_EN)
        std9 = self.upload(TEXTBOOK_EN[:2], grade=9)
        self.assertEqual((std10["grade"], std9["grade"]), (10, 9))
        # Uploads saved before grades were recorded have no grade: they are Std 10.
        self.db["sources"].update_one({"source_id": std10["source_id"]}, {"$unset": {"grade": ""}})
        self.db["questions"].update_many({"source_id": std10["source_id"]}, {"$unset": {"grade": ""}})

        def bank_size(grade):
            response = self.client.get("/api/question-bank", params={"board": "SSC", "subject": "Science 1", "language": "en", "grade": grade})
            return sum(len(l["textbook"]) for l in response.json()["lessons"])

        self.assertEqual(bank_size(10), std10["question_count"])
        self.assertEqual(bank_size(9), std9["question_count"])
        self.assertLess(std9["question_count"], std10["question_count"])
        self.assertEqual(self.client.get("/api/subjects", params={"board": "SSC", "grade": 8}).json()["subjects"], [])
        self.assertEqual([s["grade"] for s in self.client.get("/api/sources", params={"grade": 10}).json()["sources"]], [10])
        self.assertEqual(self.client.get("/api/subjects", params={"board": "SSC", "grade": 13}).status_code, 422)

        counts = self.client.get("/api/question-bank", params={"board": "SSC", "subject": "Science 1", "language": "en", "grade": 9}).json()["counts"]
        level = next(d for d, n in counts.items() if n)
        paper = self.client.post("/api/papers", json={"board": "SSC", "grade": 9, "subject": "Science 1", level: 1}).json()
        self.assertEqual(paper["grade"], 9)
        self.assertEqual([p["grade"] for p in self.client.get("/api/papers", params={"grade": 9}).json()["papers"]], [9])

    def test_edit_and_delete_question(self):
        source = self.upload(TEXTBOOK_EN)
        question = self.client.get(f"/api/sources/{source['source_id']}/question-bank").json()["lessons"][0]["textbook"][0]
        updated = self.client.patch(f"/api/questions/{question['id']}", json={"difficulty": "hard", "text": "Edited?"}).json()
        self.assertEqual((updated["difficulty"], updated["text"]), ("hard", "Edited?"))
        self.assertEqual(self.client.delete(f"/api/questions/{question['id']}").status_code, 200)
        self.assertEqual(self.client.patch(f"/api/questions/{question['id']}", json={"difficulty": "easy"}).status_code, 404)
        remaining = self.client.get("/api/sources").json()["sources"][0]["question_count"]
        self.assertEqual(remaining, source["question_count"] - 1)

    def test_delete_source_removes_questions_and_pages(self):
        source = self.upload(TEXTBOOK_EN)
        self.client.delete(f"/api/sources/{source['source_id']}")
        self.assertEqual(self.db["questions"].count_documents({}), 0)
        self.assertEqual(self.db["source_pages"].count_documents({}), 0)


if __name__ == "__main__":
    unittest.main()
