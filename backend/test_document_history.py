import io
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from backend import main


class FakeCursor:
    def __init__(self, documents):
        self.documents = list(documents)

    def sort(self, key, direction):
        self.documents.sort(key=lambda document: document[key], reverse=direction < 0)
        return self

    def skip(self, count):
        self.documents = self.documents[count:]
        return self

    def limit(self, count):
        self.documents = self.documents[:count]
        return self

    def __iter__(self):
        return iter(self.documents)


class FakeCollection:
    def __init__(self):
        self.documents = []

    def insert_many(self, documents):
        self.documents.extend(documents)

    def insert_one(self, document):
        self.documents.append(document)

    def delete_many(self, query):
        self.documents = [
            document
            for document in self.documents
            if document.get("source_id") != query.get("source_id")
        ]

    def delete_one(self, query):
        self.delete_many(query)

    def find(self, query, projection):
        matching = [
            document
            for document in self.documents
            if all(document.get(key) == value for key, value in query.items())
        ]
        if projection and projection.get("pdf_id") == 0:
            matching = [
                {key: value for key, value in document.items() if key != "pdf_id"}
                for document in matching
            ]
        return FakeCursor(matching)

    def find_one(self, query):
        return next(
            (
                document
                for document in self.documents
                if all(document.get(key) == value for key, value in query.items())
            ),
            None,
        )

    def count_documents(self, query):
        return len(self.documents)


class FakeDatabase:
    def __init__(self):
        self.collections = {}
        self.files = {}

    def __getitem__(self, name):
        if name not in self.collections:
            self.collections[name] = FakeCollection()
        return self.collections[name]


class FakeGridFSBucket:
    def __init__(self, database, bucket_name):
        self.files = database.files

    def upload_from_stream(self, filename, stream, metadata):
        file_id = str(uuid4())
        self.files[file_id] = {
            "filename": filename,
            "content": stream.read(),
            "metadata": metadata,
        }
        return file_id

    def delete(self, file_id):
        self.files.pop(file_id, None)

    def open_download_stream(self, file_id):
        return io.BytesIO(self.files[file_id]["content"])


class DocumentHistoryTests(unittest.TestCase):
    def test_upload_history_retains_and_downloads_the_original_pdf(self):
        database = FakeDatabase()
        original_pdf = b"%PDF-1.4 test source"
        with patch.object(main, "get_database", return_value=database), \
                patch.object(main, "GridFSBucket", FakeGridFSBucket), \
                patch.object(
                    main,
                    "extract_pdf_questions",
                    return_value=[{"page": 2, "text": "1. Solve 2x = 4."}],
                ):
            client = TestClient(main.app)
            upload = client.post(
                "/api/documents",
                files={"file": ("algebra.pdf", original_pdf, "application/pdf")},
                data={
                    "lesson": "Algebra",
                    "source_type": "textbook",
                    "language": "eng",
                },
            )
            self.assertEqual(upload.status_code, 200, upload.text)

            history = client.get("/api/documents")
            self.assertEqual(history.status_code, 200, history.text)
            self.assertEqual(history.json()["total"], 1)
            record = history.json()["documents"][0]
            self.assertEqual(record["source_name"], "algebra.pdf")
            self.assertEqual(record["question_count"], 1)
            self.assertEqual(record["uploaded_at"], upload.json()["uploaded_at"])

            download = client.get(
                f"/api/documents/{record['source_id']}/file"
            )
            self.assertEqual(download.status_code, 200, download.text)
            self.assertEqual(download.content, original_pdf)


if __name__ == "__main__":
    unittest.main()
