# Vidya Vikas Pratishthan Question Bank

Builds lesson-wise question banks from SSC and CBSE textbooks and guides (English
and Marathi), and creates question papers from them.

React + Tailwind CSS (frontend), FastAPI (backend) and MongoDB (database). No AI
service or API key is needed. Frontend and backend deploy together from this one
folder on Vercel, configured by one `.env` file.

## What it does

1. **Upload PDFs.** Pick the board (SSC/CBSE), standard (Std 1–12), subject, language
   (English/Marathi) and type. Every page (upload, question bank, medium check, papers) works on one
   board and standard at a time, so the same subject name for two standards never mixes; uploads made
   before the standard was recorded count as Std 10. Types:
   - **Textbook**: the exercise questions after every lesson ("Exercise" / "स्वाध्याय").
   - **Guide**: textbook questions and the guide's own questions ("Additional
     questions" / "अतिरिक्त प्रश्न"), plus the layout of any model question paper.
   - **Question paper**: a model or previous year paper. Its layout becomes the paper pattern, and
     its questions are added to the bank as PYQs, each under the textbook lesson it matches best
     (upload the subject's textbook first).

   The browser reads the PDF's text with pdf.js. Scanned pages, and Marathi pages
   in old non-Unicode fonts, are read with OCR (tesseract.js, which downloads its
   English/Marathi data on first use). Only the text is sent to the server, so any
   PDF size works. The server then finds lessons, questions, marks and model-paper
   sections with rules, and estimates each question's difficulty.
2. **Question bank.** Each lesson has three lists, each strictly from its own books: **Textbook
   questions** (the textbook's exercises), **Guide questions** (the guide's own questions and board
   papers) and **PYQs** (uploaded question papers). A question printed in both books is in both lists.
   Textbook exercises reprinted in the guide are not listed; their answers are used for answer keys.
   Filter by list and by lesson; download the
   whole bank or a single lesson (each lesson has its own Download PDF button) as its own
   lesson-wise PDF. Map and graph questions are tagged; those that need a figure printed in the
   textbook are kept in the bank but not used in papers. View questions lesson by lesson, for one upload or a whole
   subject, and download them as a PDF. Correct a question's difficulty, fix its
   text, or delete it in place.
   **Medium check** applies two rules to every board and subject: the English- and Marathi-medium
   editions of the same textbook (or guide) are translations, so each lesson must give the same
   number of questions in both; and lessons must run 1, 2, 3 … without gaps. It lists every lesson
   that breaks a rule, since that means questions were missed or wrongly split in one edition.
   Language subjects and question papers are not compared.
3. **Create question paper.** Choose the board, the medium (English, or Marathi / Semi), the subject
   (shown with its Marathi name for Marathi / Semi) and the paper type. The type sets the marks and
   time: class tests and unit tests 1 and 2 are 20 marks (40 for language subjects such as English,
   Marathi and Hindi), midterms and full-portion tests 40 marks (80 for languages); 20 marks take
   1 hour, 40 marks 2 hours and 80 marks 3 hours. For any test but the full portion, tick the lessons
   it covers. Then set the share of the marks for easy, medium and difficult questions (adding up to
   100) and the paper title. Questions are picked at random until they add up to the marks, with
   questions the Navneet guide answers first. If a model question paper was uploaded for the subject,
   questions are placed in its sections by question type; otherwise they are grouped by difficulty.
   An 80-mark language paper starts with a 10-mark unseen passage and a 10-mark poetry section.
   Text is taken from an uploaded model paper when it can be extracted; otherwise the paper uses
   built-in English or Marathi material. Open-ended reading questions include marking guidance in
   the answer key.
   - **Answer key**: every paper has one ("Answer key" on the paper page), with the answers printed
     in the subject's Navneet guide: a guide question's own answer, or that of the matching guide
     question for textbook and previous-year questions.
   - **Marathi / Semi**: the paper is made from the English books and translated to Marathi on the
     paper page (same questions in both); each language and its answer key download separately.
4. **Translate to Marathi.** English papers are translated with the translator
   built into Google Chrome 138+ or Microsoft Edge on a computer. It runs on the
   device and is free. The translation is saved and can be opened in any browser.
   You can also create papers directly in Marathi from Marathi books.

"Download PDF" opens the browser's print dialog: choose **Save as PDF**.
The printable paper and Word export use the supplied SSC-style three-column
header, with candidate details, paper title and subject, time and total marks.
Instructions and section headings are styled to match the reference papers.

### Limits

Questions are found with rules, so the result depends on the book's layout:
- Lessons are found from the table of contents, "Lesson 3" / "पाठ ३" headings, or
  a "3. Title" line at the top of a page.
- Questions must be numbered or lettered (1., (a), अ., (i)...).
- Two-column pages and tables may come out jumbled.
- Difficulty comes from printed marks and the kind of question (MCQ or fill in the
  blank: easy; explain or give reasons: medium; describe in detail or prove:
  difficult).

Check each bank after uploading and correct it there. Upload only documents you
are authorized to use.

## Configuration: one `.env` file

All settings live in one `.env` file in the repository root. Copy
`.env.example` to `.env`. The backend (`backend/main.py`) and the frontend
(`frontend/vite.config.js`) both read it.

| Variable | Required | Purpose |
|---|---|---|
| `MONGODB_URI` | yes | MongoDB connection string. On Vercel, use MongoDB Atlas. |
| `MONGODB_DATABASE` | yes | Database name (default `vidya_vikas_pratishthan`). |
| `VITE_API_BASE_URL` | no | Keep `/api`. |
| `CORS_ORIGINS` | no | Local development only. |
| `FRONTEND_PORT`, `MONGO_ROOT_*` | no | Docker Compose only. |

## Deploy to Vercel

1. Push this folder to GitHub.
2. Create a MongoDB Atlas cluster. In Network Access, allow `0.0.0.0/0`.
3. In Vercel, import the repository and keep **Root Directory** as the
   repository root. `vercel.json` sets the build and the `/api` routes.
4. Under **Settings → Environment Variables**, click **Import .env** and choose
   your `.env`. Set `MONGODB_URI` to the Atlas connection string there.
5. Deploy, then open `/api/health`. It should report `"database": "connected"`.

## Run locally

Requires Python 3.10+ and Node 20+.

```sh
python -m venv .venv
.venv/Scripts/activate            # macOS/Linux: source .venv/bin/activate
pip install -r backend/requirements-dev.txt
uvicorn backend.main:app --reload # API on http://localhost:8000
```

In a second terminal:

```sh
cd frontend
npm ci
npm run dev                       # app on http://localhost:5173
```

Set `MONGODB_URI=mongodb://localhost:27017` in `.env` for a local MongoDB. The dev server
forwards `/api` to `http://localhost:8000`; if the API runs on another port, start it with
`API_PROXY_TARGET=http://127.0.0.1:<port> npm run dev`.
Alternatively, `docker compose up --build` runs MongoDB, the API and the app at
http://localhost:8080.

Run the backend tests with `python -m pytest backend`.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Database status |
| GET | `/api/subjects?board=&grade=` | Subjects uploaded for a board |
| POST | `/api/sources` | Start an upload |
| POST | `/api/sources/{id}/pages` | Send extracted page text: `{"pages": [{"page": 1, "text": "..."}]}` |
| POST | `/api/sources/{id}/complete` | Find lessons and questions in the page text (safe to repeat) |
| GET / DELETE | `/api/sources`, `/api/sources/{id}` | List or delete uploads (deleting removes their questions) |
| GET | `/api/sources/{id}/question-bank` | Lesson-wise bank of one upload |
| GET | `/api/question-bank?board=&grade=&subject=&language=` | Lesson-wise bank of a subject, with difficulty counts |
| GET | `/api/medium-check?board=&grade=&subject=` | English vs Marathi question counts per lesson for each textbook and guide (subject optional) |
| POST | `/api/papers` | Create a paper: `board`, `subject`, `language`, `paper_type`, `lessons`, and `easy`/`medium`/`hard` as percentages of the marks |
| GET | `/api/paper-types?subject=` | Marks and time of each paper type for a subject |
| GET / DELETE | `/api/papers`, `/api/papers/{id}` | List, open or delete papers |
| PATCH / DELETE | `/api/questions/{id}` | Change a question's `text` or `difficulty`, or delete it |
| PUT | `/api/papers/{id}/translations/mr` | Save the Marathi translation |
