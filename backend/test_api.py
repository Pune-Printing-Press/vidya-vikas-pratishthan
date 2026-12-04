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

    def upload(self, pages, source_type="textbook", subject="Science 1", language="en", batch=2):
        source = self.client.post(
            "/api/sources",
            json={
                "board": "SSC",
                "subject": subject,
                "language": language,
                "source_type": source_type,
                "file_name": f"{source_type}.pdf",
                "total_pages": len(pages),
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

    def test_guide_bank_has_textbook_and_guide_questions_and_model_paper(self):
        source = self.upload(GUIDE_EN, source_type="guide")
        self.assertEqual(source["model_paper_count"], 1)
        lessons = self.client.get(f"/api/sources/{source['source_id']}/question-bank").json()["lessons"]
        gravitation = next(l for l in lessons if l["lesson_title"] == "Gravitation")
        self.assertEqual(len(gravitation["textbook"]), 2)
        self.assertEqual(len(gravitation["guide"]), 2)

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
