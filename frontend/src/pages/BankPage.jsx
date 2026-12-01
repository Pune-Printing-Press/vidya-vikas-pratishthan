import { useState } from "react";
import { flushSync } from "react-dom";
import QuestionBankDocument, { lessonId, lessonName } from "../components/QuestionBankDocument.jsx";
import { Alert, Button, Card, EmptyState, Field, Segmented, inputClass } from "../components/ui.jsx";
import { api, withQuery } from "../lib/api.js";
import { BANK_PARTS, BOARDS, DIFFICULTIES, LANGUAGES, SOURCE_TYPES, label } from "../lib/constants.js";
import { useLoad, useSubjects } from "../lib/hooks.js";
import { printDocument } from "../lib/print.js";

const ALL_PARTS = BANK_PARTS.map((part) => part.id);

function countQuestions(lessons, parts = ALL_PARTS) {
  return lessons.reduce((sum, lesson) => sum + parts.reduce((n, part) => n + (lesson[part] || []).length, 0), 0);
}

function SourceBank({ sourceId, navigate }) {
  const { data, error, loading, reload } = useLoad(() => api(`/sources/${sourceId}/question-bank`), [sourceId]);
  if (loading && !data) return <p className="text-sm text-slate-500">Loading question bank…</p>;
  if (error) return <Alert>{error}</Alert>;

  const { source, lessons } = data;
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
            subject={source.subject}
            title={title}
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
  const [part, setPart] = useState("all");
  const [lessonFilter, setLessonFilter] = useState("all");
  const [printing, setPrinting] = useState(null); // one lesson being saved as its own PDF
  const subjects = useSubjects(board);
  const chosen = subject && subjects.includes(subject) ? subject : subjects[0] || "";
  const { data, error, loading, reload } = useLoad(
    () => (chosen ? api(withQuery("/question-bank", { board, subject: chosen, language })) : Promise.resolve(null)),
    [board, chosen, language],
  );

  const parts = part === "all" ? ALL_PARTS : [part];
  const partInfo = BANK_PARTS.find((item) => item.id === part);
  const allLessons = data?.lessons || [];
  const withParts = allLessons.filter((lesson) => countQuestions([lesson], parts));
  const single = printing || allLessons.find((lesson) => lessonId(lesson) === lessonFilter);
  const lessons = single ? [single] : withParts;
  const shownCount = countQuestions(lessons, parts);
  const kind = partInfo ? partInfo.title : "Question Bank";
  const title = single ? `${chosen} – ${lessonName(single, language)} – ${kind}` : `${chosen} – ${kind}`;

  function downloadLesson(lesson) {
    const name = `${chosen} – ${lessonName(lesson, language)} – ${kind}`;
    flushSync(() => setPrinting(lesson)); // show only this lesson while the print dialog is open
    printDocument(`${board} ${name}`);
    setPrinting(null);
  }
  const filterOptions = [
    { id: "all", label: `All (${countQuestions(allLessons)})` },
    ...BANK_PARTS.map((item) => ({ id: item.id, label: `${item.label} (${countQuestions(allLessons, [item.id])})` })),
  ];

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
        {data && (
          <div className="mt-4 grid gap-4 lg:grid-cols-[auto_minmax(0,1fr)] lg:items-end">
            <Field label="Questions from">
              <Segmented name="Questions from" onChange={setPart} options={filterOptions} value={part} />
            </Field>
            <Field hint="Each lesson also has its own Download PDF button." label="Lesson">
              <select className={inputClass} onChange={(e) => setLessonFilter(e.target.value)} value={lessonFilter}>
                <option value="all">All lessons ({withParts.length})</option>
                {withParts.map((lesson) => (
                  <option key={lessonId(lesson)} value={lessonId(lesson)}>
                    {lessonName(lesson, language)} ({countQuestions([lesson], parts)})
                  </option>
                ))}
              </select>
            </Field>
          </div>
        )}
      </Card>

      {error && <Alert>{error}</Alert>}
      {loading && !data && chosen && <p className="text-sm text-slate-500">Loading question bank…</p>}
      {!chosen && <EmptyState title={`No ${board} subjects yet`}>Upload a textbook or guide first.</EmptyState>}
      {data && (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3 print:hidden">
            <div className="flex flex-wrap gap-2 text-sm">
              <span className="rounded-lg bg-white px-3 py-1.5 font-semibold text-slate-800 ring-1 ring-slate-200">
                {shownCount} questions shown
              </span>
              {DIFFICULTIES.map((d) => (
                <span className={`rounded-lg px-3 py-1.5 font-medium ring-1 ring-inset ${d.badge}`} key={d.id}>
                  {d.label}: {data.counts[d.id]}
                </span>
              ))}
              <span className="rounded-lg bg-white px-3 py-1.5 text-slate-600 ring-1 ring-slate-200">
                {data.model_paper ? `Paper layout: ${data.model_paper.title}` : "No model paper yet"}
              </span>
            </div>
            <Button disabled={!shownCount} onClick={() => printDocument(`${board} ${title}`)}>
              Download PDF
            </Button>
          </div>
          {shownCount ? (
            <div className="rounded-xl border border-slate-200 shadow-sm print:border-0 print:shadow-none">
              <QuestionBankDocument
                board={board}
                language={language}
                lessons={lessons}
                onChanged={reload}
                onDownloadLesson={single ? undefined : downloadLesson}
                parts={parts}
                subject={chosen}
                title={title}
              />
            </div>
          ) : (
            <EmptyState title={`No ${partInfo ? partInfo.label : label(LANGUAGES, language)} questions for ${chosen}`}>
              {partInfo?.id === "pyq"
                ? "Upload a previous year question paper for this subject (type: Question paper)."
                : partInfo?.id === "guide"
                  ? "Upload the Navneet guide for this subject (type: Guide)."
                  : `Upload the ${label(LANGUAGES, language)} textbook or guide for this subject.`}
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
