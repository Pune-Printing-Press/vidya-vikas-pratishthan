import { useRef, useState } from "react";
import { Alert, Button, Card, EmptyState, Field, GradeSelect, Segmented, SubjectInput, inputClass } from "../components/ui.jsx";
import { api } from "../lib/api.js";
import { BOARDS, LANGUAGES, SOURCE_TYPES, gradeLabel, label } from "../lib/constants.js";
import { MEDIUMS, bookLanguage } from "../lib/mediums.js";
import { useGrade, useLoad, useSubjects } from "../lib/hooks.js";

const BATCH_PAGES = 20;
const BATCH_CHARS = 1_500_000; // keeps each request far below Vercel's 4.5 MB limit
const RETRIES = 2;

function wait(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function withRetry(request) {
  for (let attempt = 0; ; attempt += 1) {
    try {
      return await request();
    } catch (error) {
      const retryable = error.status === 0 || error.status === 429 || error.status >= 500;
      if (!retryable || attempt >= RETRIES) throw error;
      await wait(3000 * (attempt + 1));
    }
  }
}

export default function UploadPage({ navigate }) {
  const [board, setBoard] = useState("SSC");
  const [grade, setGrade] = useGrade();
  const [subject, setSubject] = useState("");
  const [medium, setMedium] = useState("en");
  const language = bookLanguage(medium, subject); // the language the PDF is read (and OCR'd) in
  const [sourceType, setSourceType] = useState("textbook");
  const [forceOcr, setForceOcr] = useState(false);
  const [file, setFile] = useState(null);
  const [job, setJob] = useState(null);
  const [formError, setFormError] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);
  const stopRequested = useRef(false);
  const subjects = useSubjects(board, grade, refreshKey);
  const uploads = useLoad(() => api("/sources"), [refreshKey]);
  const running = job?.state === "running";

  async function run(current) {
    stopRequested.current = false;
    let state = { ...current, state: "running", error: "", status: "" };
    setJob(state);
    const { createOcr, readPage } = await import("../lib/pdfText.js");
    const ocr = createOcr(state.language, (status) => setJob((job) => ({ ...job, status })));
    const total = state.source.total_pages;
    try {
      while (state.nextPage <= total) {
        if (stopRequested.current) {
          setJob({ ...state, state: "stopped", status: "" });
          return;
        }
        const batch = [];
        let chars = 0;
        let ocrPages = 0;
        for (let number = state.nextPage; number <= total && batch.length < BATCH_PAGES && chars < BATCH_CHARS; number += 1) {
          setJob((job) => ({ ...job, status: `Reading page ${number} of ${total}…` }));
          const page = await readPage(state.pdf, number, { language: state.language, forceOcr: state.forceOcr, ocr });
          batch.push({ page: page.page, text: page.text });
          chars += page.text.length;
          if (page.ocr) ocrPages += 1;
          if (page.garbled && !state.forceOcr) {
            // A book in an old Marathi font: some of its pages pass the check, so read every page with OCR.
            state.garbledPages = (state.garbledPages || 0) + 1;
            if (state.garbledPages >= 3) state = { ...state, forceOcr: true };
          }
        }
        setJob((job) => ({ ...job, status: `Saving pages ${batch[0].page}–${batch[batch.length - 1].page}…` }));
        await withRetry(() => api(`/sources/${state.source.source_id}/pages`, { method: "POST", body: { pages: batch } }));
        state = { ...state, nextPage: batch[batch.length - 1].page + 1, ocrPages: state.ocrPages + ocrPages };
        setJob({ ...state });
      }
      setJob({ ...state, status: "Finding lessons and questions…" });
      const source = await withRetry(() => api(`/sources/${state.source.source_id}/complete`, { method: "POST" }));
      setJob({ ...state, source, state: "done", status: "" });
      setFile(null);
      setRefreshKey((key) => key + 1);
    } catch (error) {
      setJob({ ...state, state: "failed", status: "", error: error.message });
    } finally {
      await ocr.close();
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setFormError("");
    if (!subject.trim()) return setFormError("Enter the subject.");
    if (!file) return setFormError("Choose a PDF file.");

    let pdf;
    try {
      const { openPdf } = await import("../lib/pdfText.js");
      pdf = await openPdf(file);
    } catch (error) {
      return setFormError(error.message || "This file could not be opened as a PDF.");
    }
    let source;
    try {
      source = await api("/sources", {
        method: "POST",
        body: { board, grade, subject, language, source_type: sourceType, file_name: file.name, total_pages: pdf.numPages },
      });
    } catch (error) {
      return setFormError(error.message);
    }
    event.target.reset();
    run({ source, pdf, language, forceOcr, nextPage: 1, ocrPages: 0 });
  }

  async function removeUpload(source) {
    if (!window.confirm(`Delete "${source.file_name}" and its ${source.question_count} questions?`)) return;
    try {
      await api(`/sources/${source.source_id}`, { method: "DELETE" });
      setRefreshKey((key) => key + 1);
    } catch (error) {
      window.alert(error.message);
    }
  }

  const percent = job ? Math.round(((job.nextPage - 1) / job.source.total_pages) * 100) : 0;

  return (
    <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
      <Card title="Upload a PDF" description="Questions are found lesson by lesson and saved to the subject's question bank.">
        <form className="space-y-5" onSubmit={handleSubmit}>
          <div className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_10rem]">
            <Field label="Board" required>
              <Segmented name="Board" onChange={setBoard} options={BOARDS} value={board} />
            </Field>
            <Field hint="The class the book is for." label="Standard" required>
              <GradeSelect onChange={setGrade} value={grade} />
            </Field>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field hint="Use the same name for the English and Marathi books." label="Subject" required>
              <SubjectInput onChange={setSubject} subjects={subjects} value={subject} />
            </Field>
            <Field
              hint={`Read as ${label(LANGUAGES, language)}${/english|marathi/i.test(subject) ? " (a language subject keeps its own language)" : ""}.`}
              label="Medium"
              required
            >
              <Segmented name="Medium" onChange={setMedium} options={MEDIUMS} value={medium} />
            </Field>
          </div>
          <Field label="Type of PDF" required>
            <Segmented name="Type of PDF" onChange={setSourceType} options={SOURCE_TYPES} value={sourceType} />
          </Field>
          <Field hint="Any size. The PDF is read in your browser; only its text is sent." label="PDF file" required>
            <input
              accept="application/pdf,.pdf"
              className={`${inputClass} px-0 py-0 file:mr-3 file:h-11 file:border-0 file:border-r file:border-slate-300 file:bg-slate-50 file:px-4 file:text-sm file:font-medium file:text-slate-700`}
              disabled={running}
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              type="file"
            />
          </Field>
          <label className="flex items-start gap-2 text-sm text-slate-700">
            <input checked={forceOcr} className="mt-1" onChange={(e) => setForceOcr(e.target.checked)} type="checkbox" />
            <span>
              Scanned book: read every page with OCR
              <span className="block text-xs text-slate-500">
                Scanned pages are detected automatically. Tick this if the questions come out garbled. OCR takes a few
                seconds per page.
              </span>
            </span>
          </label>
          <Alert>{formError}</Alert>
          <Button busy={running} disabled={running} type="submit">
            {running ? "Reading PDF…" : "Upload and find questions"}
          </Button>
        </form>

        {job && (
          <div aria-live="polite" className="mt-6 rounded-lg border border-slate-200 bg-slate-50 p-4">
            <div className="flex items-center justify-between gap-3 text-sm">
              <span className="truncate font-semibold text-slate-800">{job.source.file_name}</span>
              <span className="shrink-0 text-slate-500">{percent}%</span>
            </div>
            <div className="mt-2 h-2 overflow-hidden rounded-full bg-slate-200">
              <div className="h-full rounded-full bg-brand transition-all" style={{ width: `${percent}%` }} />
            </div>
            <p className="mt-2 text-sm text-slate-600">
              {job.status || `${job.nextPage - 1} of ${job.source.total_pages} pages saved`}
              {job.ocrPages > 0 && ` · ${job.ocrPages} pages read with OCR`}
            </p>
            {running && (
              <Button className="mt-3" onClick={() => (stopRequested.current = true)} variant="secondary">
                Stop
              </Button>
            )}
            {(job.state === "failed" || job.state === "stopped") && (
              <div className="mt-3 space-y-3">
                <Alert tone={job.state === "failed" ? "error" : "warning"}>
                  {job.state === "failed" ? job.error : "Stopped."} Pages saved so far are kept.
                </Alert>
                <Button onClick={() => run(job)}>Continue from page {job.nextPage}</Button>
              </div>
            )}
            {job.state === "done" && (
              <div className="mt-3 space-y-3">
                <Alert tone={job.source.question_count ? "success" : "warning"}>
                  {job.source.question_count
                    ? `Done: ${job.source.question_count} questions found${
                        job.source.model_paper_count ? ` and ${job.source.model_paper_count} model paper layout(s)` : ""
                      }. Check them in the question bank, where you can correct difficulty or text.`
                    : "No questions were found. If the PDF is scanned or the text looks garbled, upload it again with OCR ticked."}
                </Alert>
                <Button onClick={() => navigate(`bank/${job.source.source_id}`)}>Open question bank</Button>
              </div>
            )}
          </div>
        )}
      </Card>

      <Card
        actions={
          <Button onClick={() => setRefreshKey((key) => key + 1)} variant="secondary">
            Refresh
          </Button>
        }
        title="Uploaded PDFs"
      >
        <Alert>{uploads.error}</Alert>
        {uploads.data?.sources.length === 0 && (
          <EmptyState title="Nothing uploaded yet">Upload a textbook or guide to start the question bank.</EmptyState>
        )}
        <ul className="divide-y divide-slate-100">
          {uploads.data?.sources.map((source) => (
            <li className="flex flex-wrap items-center gap-3 py-3" key={source.source_id}>
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-semibold text-slate-800">{source.file_name}</p>
                <p className="text-xs text-slate-500">
                  {source.board} · {gradeLabel(source.grade)} · {source.subject} · {label(LANGUAGES, source.language)} ·{" "}
                  {label(SOURCE_TYPES, source.source_type)} · {source.question_count} questions
                  {source.status !== "ready" && (
                    <span className="ml-1 font-semibold text-amber-700">
                      · incomplete ({source.pages_done}/{source.total_pages} pages)
                    </span>
                  )}
                </p>
              </div>
              <Button onClick={() => navigate(`bank/${source.source_id}`)} variant="ghost">
                Question bank
              </Button>
              <Button disabled={running} onClick={() => removeUpload(source)} variant="danger">
                Delete
              </Button>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
