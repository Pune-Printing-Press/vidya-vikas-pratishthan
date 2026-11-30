import { useState } from "react";
import QuestionBankDocument from "../components/QuestionBankDocument.jsx";
import { Alert, Button, Card, EmptyState, Field, Segmented, inputClass } from "../components/ui.jsx";
import { api, withQuery } from "../lib/api.js";
import { BOARDS, DIFFICULTIES, LANGUAGES, SOURCE_TYPES, label } from "../lib/constants.js";
import { useLoad, useSubjects } from "../lib/hooks.js";
import { printDocument } from "../lib/print.js";

function countQuestions(lessons) {
  return lessons.reduce((sum, lesson) => sum + lesson.textbook.length + lesson.guide.length, 0);
}

function SourceBank({ sourceId, navigate }) {
  const { data, error, loading, reload } = useLoad(() => api(`/sources/${sourceId}/question-bank`), [sourceId]);
  if (loading && !data) return <p className="text-sm text-slate-500">Loading question bank…</p>;
  if (error) return <Alert>{error}</Alert>;

  const { source, lessons } = data;
  const showGuide = source.source_type !== "textbook";
  const title = `${source.subject} – Question Bank`;
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 print:hidden">
        <div>
          <p className="text-sm font-semibold text-slate-800">{source.file_name}</p>
          <p className="text-xs text-slate-500">
            {label(SOURCE_TYPES, source.source_type)} · {countQuestions(lessons)} questions in {lessons.length} lessons
          </p>
        </div>
        <div className="flex gap-2">
          <Button onClick={() => navigate("bank")} variant="secondary">
            Whole subject
          </Button>
          <Button disabled={!lessons.length} onClick={() => printDocument(`${source.board} ${title}`)}>
            Download PDF
          </Button>
        </div>
      </div>
      {source.status !== "ready" && (
        <Alert tone="warning">
          This upload stopped at page {source.pages_done} of {source.total_pages}, so some lessons may be missing.
        </Alert>
      )}
      {lessons.length ? (
        <div className="rounded-xl border border-slate-200 shadow-sm print:border-0 print:shadow-none">
          <QuestionBankDocument
            board={source.board}
            language={source.language}
            lessons={lessons}
            onChanged={reload}
            showGuide={showGuide}
            subject={source.subject}
            title={showGuide ? `${title} (Textbook + Guide)` : title}
          />
        </div>
      ) : (
        <EmptyState title="No questions were found in this PDF" />
      )}
    </div>
  );
}

function SubjectBank() {
  const [board, setBoard] = useState("SSC");
  const [subject, setSubject] = useState("");
  const [language, setLanguage] = useState("en");
  const subjects = useSubjects(board);
  const chosen = subject && subjects.includes(subject) ? subject : subjects[0] || "";
  const { data, error, loading, reload } = useLoad(
    () => (chosen ? api(withQuery("/question-bank", { board, subject: chosen, language })) : Promise.resolve(null)),
    [board, chosen, language],
  );

  return (
    <div className="space-y-5">
      <Card className="print:hidden">
        <div className="grid gap-4 md:grid-cols-[auto_minmax(0,1fr)_auto] md:items-end">
          <Field label="Board">
            <Segmented name="Board" onChange={setBoard} options={BOARDS.map(({ id, label }) => ({ id, label }))} value={board} />
          </Field>
          <Field label="Subject">
            <select className={inputClass} disabled={!subjects.length} onChange={(e) => setSubject(e.target.value)} value={chosen}>
              {!subjects.length && <option>No subjects uploaded</option>}
              {subjects.map((item) => (
                <option key={item}>{item}</option>
              ))}
            </select>
          </Field>
          <Field label="Language">
            <Segmented name="Language" onChange={setLanguage} options={LANGUAGES} value={language} />
          </Field>
        </div>
      </Card>

      {error && <Alert>{error}</Alert>}
      {loading && !data && chosen && <p className="text-sm text-slate-500">Loading question bank…</p>}
      {!chosen && <EmptyState title={`No ${board} subjects yet`}>Upload a textbook or guide first.</EmptyState>}
      {data && (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3 print:hidden">
            <div className="flex flex-wrap gap-2 text-sm">
              <span className="rounded-lg bg-white px-3 py-1.5 font-semibold text-slate-800 ring-1 ring-slate-200">
                {data.total} questions
              </span>
              {DIFFICULTIES.map((d) => (
                <span className={`rounded-lg px-3 py-1.5 font-medium ring-1 ring-inset ${d.badge}`} key={d.id}>
                  {d.label}: {data.counts[d.id]}
                </span>
              ))}
              <span className="rounded-lg bg-white px-3 py-1.5 text-slate-600 ring-1 ring-slate-200">
                {data.model_paper ? `Model paper: ${data.model_paper.title}` : "No model paper yet"}
              </span>
            </div>
            <Button disabled={!data.total} onClick={() => printDocument(`${board} ${chosen} Question Bank`)}>
              Download PDF
            </Button>
          </div>
          {data.total ? (
            <div className="rounded-xl border border-slate-200 shadow-sm print:border-0 print:shadow-none">
              <QuestionBankDocument
                board={board}
                language={language}
                lessons={data.lessons}
                onChanged={reload}
                showGuide
                subject={chosen}
                title={`${chosen} – Question Bank`}
              />
            </div>
          ) : (
            <EmptyState title={`No ${label(LANGUAGES, language)} questions for ${chosen}`}>
              Upload the {label(LANGUAGES, language)} textbook or guide for this subject.
            </EmptyState>
          )}
        </>
      )}
    </div>
  );
}

export default function BankPage({ param, navigate }) {
  return param ? <SourceBank navigate={navigate} sourceId={param} /> : <SubjectBank />;
}
