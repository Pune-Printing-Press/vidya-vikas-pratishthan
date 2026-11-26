# Vidya Vikas Pratishthan Question Bank

A full-stack question-bank application with React, Tailwind CSS, FastAPI, and
MongoDB. It extracts numbered exercise questions from authorized PDF sources.

## Question extraction

- Upload a textbook or guide PDF, provide its lesson, and choose English, Hindi,
  or Marathi OCR.
- Searchable PDFs use their embedded text. Scanned pages are recognized with
  Tesseract OCR, then numbered question blocks are detected.
- Upload both sources using the same lesson name to view their questions
  together. A guide upload alone cannot provide textbook questions that are not
  present in that guide.
- Generate a question paper by randomly selecting a requested number of
  questions from a lesson bank, setting marks per question and duration, and
  downloading a formatted PDF.
- Original PDFs are retained in MongoDB GridFS. Upload history records the
  lesson, source type, filename, upload date, and extracted-question count, with
  a download link for each original.
- OCR and question-boundary detection can make mistakes. Review each result
  against its cited source page.
- Upload only documents you own or are authorized to process and reproduce.

This is an OCR and question-detection MVP, not a custom-trained subject model.
It is limited to numbered question formats and PDFs of at most 20 MB and 100
pages.

## API endpoints

- `POST /api/documents` uploads a PDF, extracts questions, and records the
  original in GridFS.
- `GET /api/documents?limit=20&skip=0` lists upload history.
- `GET /api/documents/{source_id}/file` downloads an original PDF.
- `GET /api/questions?lesson=...` loads a lesson's question bank.
- `POST /api/question-papers` returns a randomly assembled PDF.

When running locally, interactive API documentation is available at
`http://localhost:8000/docs`.

## Run the complete stack

1. Copy `.env.example` to `.env` in the repository root.
2. Start Docker Desktop, then run:

   ```sh
   docker compose up --build
   ```

3. Open [http://localhost:8080](http://localhost:8080). The page checks the
   FastAPI and MongoDB connection; the API is also available at
   [http://localhost:8080/api/health](http://localhost:8080/api/health).

Compose starts MongoDB with a persistent volume. Set `MONGODB_URI` in the root
`.env` to your MongoDB connection string when using a hosted database. Keep
credentials out of `.env.example`.

The backend Docker image installs Tesseract and English, Hindi, and Marathi
language data, plus a Unicode font for generated PDFs. For local backend
development, install the same Tesseract packages and language data on the host
before uploading scanned PDFs. Hindi and Marathi PDF output needs Nirmala UI on
Windows or Noto Sans Devanagari on Linux.

## Run services locally without Docker

Create and activate a Python virtual environment, install
`backend/requirements.txt`, and run the API from the repository root:

```sh
python -m pip install -r backend/requirements.txt
uvicorn backend.main:app --reload
```

Set `MONGODB_URI=mongodb://localhost:27017` in the root `.env` when using a
local MongoDB server. In another terminal:

```sh
cd frontend
npm ci
npm run dev
```

Open the Vite URL shown in the terminal. Vite proxies `/api` requests to
FastAPI at `http://localhost:8000`.
