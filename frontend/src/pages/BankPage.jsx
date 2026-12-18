import { useState } from "react";
import { flushSync } from "react-dom";
import QuestionBankDocument, { lessonId, lessonName } from "../components/QuestionBankDocument.jsx";
import { Alert, Button, Card, EmptyState, Field, GradeSelect, Segmented, inputClass } from "../components/ui.jsx";
import { api, withQuery } from "../lib/api.js";
import { BANK_PARTS, BOARDS, DIFFICULTIES, LANGUAGES, SOURCE_TYPES, gradeLabel, label } from "../lib/constants.js";
import { useGrade, useLoad, useSubjects } from "../lib/hooks.js";
import { MEDIUMS, bookLanguage, subjectName, subjectsFor } from "../lib/mediums.js";
import { printDocument } from "../lib/print.js";

const ALL_PARTS = BANK_PARTS.map((part) => part.id);

function countQuestions(lessons, parts = ALL_PARTS) {
  return lessons.reduce((sum, lesson) => sum + parts.reduce((n, part) => n + (lesson[part] || []).length, 0), 0);
}

/** A row of tabs (scrolls sideways when there are many lessons). */
function Tabs({ label, tabs, value, onChange, small }) {
  return (
    <div>
      <p className="mb-1 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">{label}</p>
      <div aria-label={label} className="flex gap-1 overflow-x-auto border-b border-slate-200" role="tablist">
        {tabs.map((tab) => (
          <button
            aria-selected={value === tab.id}
            className={`shrink-0 whitespace-nowrap border-b-2 px-3 font-semibold transition-colors ${small ? "py-1.5 text-xs" : "py-2 text-sm"} ${
              value === tab.id ? "border-brand text-brand" : "border-transparent text-slate-500 hover:text-slate-800"
            }`}
            key={tab.id}
            onClick={() => onChange(tab.id)}
            role="tab"
            type="button"
          >
            {tab.label}
          </button>
        ))}
      </div>
    </div>
  );
}

function SourceBank({ sourceId, navigate }) {
  const { data, error, loading, reload } = useLoad(() => api(`/sources/${sourceId}/question-bank`), [sourceId]);
  if (loading && !data) return <p className="text-sm text-slate-500">Loading question bank…</p>;
  if (error) return <Alert>{error}</Alert>;

  const { source, lessons, reprinted } = data;
  const title = `${source.subject} – Question Bank`;
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 print:hidden">
        <div>
          <p className="text-sm font-semibold text-slate-800">{source.file_name}</p>
          <p className="text-xs text-slate-500">
            {gradeLabel(source.grade)} · {label(SOURCE_TYPES, source.source_type)} · {countQuestions(lessons)} questions in {lessons.length} lessons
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
      {reprinted > 0 && (
        <p className="text-sm text-slate-500 print:hidden">
          {reprinted} textbook exercise questions reprinted in this guide are not listed: they appear under Textbook questions
          from the textbook itself, and their answers here are used for answer keys.
        </p>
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
  const [grade, setGrade] = useGrade();
  const [subject, setSubject] = useState("");
  const [medium, setMedium] = useState("en");
  const [part, setPart] = useState("all");
  const [lessonFilter, setLessonFilter] = useState("all");
  const [printing, setPrinting] = useState(null); // {lesson, part}: one lesson being saved as its own PDF
  const subjects = useSubjects(board, grade);
  const mediumSubjects = subjectsFor(medium, subjects);
  const chosen = subject && mediumSubjects.includes(subject) ? subject : mediumSubjects[0] || "";
  const language = bookLanguage(medium, chosen);
  const { data, error, loading, reload } = useLoad(
    () => (chosen ? api(withQuery("/question-bank", { board, grade, subject: chosen, language })) : Promise.resolve(null)),
    [board, grade, chosen, language],
  );

  const activePart = printing ? printing.part : part; // a lesson's own PDF button picks its source
  const parts = activePart === "all" ? ALL_PARTS : [activePart];
  const partInfo = BANK_PARTS.find((item) => item.id === activePart);
  const allLessons = data?.lessons || [];
  const withParts = allLessons.filter((lesson) => countQuestions([lesson], parts));
  // While saving a PDF, `printing` decides what is shown: one lesson, or (lesson null) the whole bank.
  const single = printing ? printing.lesson : allLessons.find((lesson) => lessonId(lesson) === lessonFilter);
  const lessons = single ? [single] : withParts;
  const shownCount = countQuestions(lessons, parts);
  const kind = partInfo ? partInfo.title : "Question Bank";
  const title = single ? `${chosen} – ${lessonName(single, language)} – ${kind}` : `${chosen} – ${kind}`;

  function downloadBank(partId) {
    const info = BANK_PARTS.find((item) => item.id === partId);
    flushSync(() => setPrinting({ lesson: null, part: partId })); // the whole subject, lesson by lesson
    printDocument(`${board} ${chosen} – ${info ? info.title : "Question Bank"}`);
    setPrinting(null);
  }

  function downloadLesson(lesson, partId) {
    const info = BANK_PARTS.find((item) => item.id === partId);
    const name = `${chosen} – ${lessonName(lesson, language)} – ${info ? info.title : "Question Bank"}`;
    flushSync(() => setPrinting({ lesson, part: partId })); // show only this lesson while the print dialog is open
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
        <div className="grid gap-4 md:grid-cols-[auto_9rem_auto_minmax(0,1fr)] md:items-end">
          <Field label="Board">
            <Segmented name="Board" onChange={setBoard} options={BOARDS.map(({ id, label }) => ({ id, label }))} value={board} />
          </Field>
          <Field label="Standard">
            <GradeSelect onChange={setGrade} value={grade} />
          </Field>
          <Field label="Medium">
            <Segmented name="Medium" onChange={setMedium} options={MEDIUMS} value={medium} />
          </Field>
          <Field label={medium === "mr" ? "विषय (Subject)" : "Subject"}>
            <select className={inputClass} disabled={!mediumSubjects.length} onChange={(e) => setSubject(e.target.value)} value={chosen}>
              {!mediumSubjects.length && <option>No subjects uploaded</option>}
              {mediumSubjects.map((item) => (
                <option key={item} value={item}>
                  {subjectName(item, medium)}
                </option>
              ))}
            </select>
          </Field>
        </div>
        {data && (
          <div className="mt-5 space-y-3">
            <Tabs
              label="Questions from"
              onChange={(id) => {
                setPart(id);
                setLessonFilter("all");
              }}
              tabs={filterOptions}
              value={part}
            />
            <Tabs
              label="Lesson"
              onChange={setLessonFilter}
              small
              tabs={[
                { id: "all", label: `All lessons (${withParts.length})` },
                ...withParts.map((lesson) => ({
                  id: lessonId(lesson),
                  label: `${lesson.lesson_number ? `${lesson.lesson_number}. ` : ""}${lesson.lesson_title} (${countQuestions([lesson], parts)})`,
                })),
              ]}
              value={lessonFilter}
            />
            <p className="text-xs text-slate-500">
              Download PDF saves the tab shown; each lesson also has PDF buttons for its textbook, guide and PYQ questions.
            </p>
          </div>
        )}
      </Card>

      {error && <Alert>{error}</Alert>}
      {loading && !data && chosen && <p className="text-sm text-slate-500">Loading question bank…</p>}
      {!chosen && <EmptyState title={`No ${board} ${gradeLabel(grade)} subjects yet`}>Upload a textbook or guide first.</EmptyState>}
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
          <div className="flex flex-wrap items-center gap-2 rounded-xl bg-white p-3 text-sm ring-1 ring-slate-200 print:hidden">
            <span className="font-semibold text-slate-700">Download the whole {chosen} bank:</span>
            {[{ id: "all", label: "Full bank", title: "Question Bank" }, ...BANK_PARTS].map((item) => {
              const count = countQuestions(allLessons, item.id === "all" ? ALL_PARTS : [item.id]);
              return (
                <Button disabled={!count} key={item.id} onClick={() => downloadBank(item.id)} variant="secondary">
                  {item.label} ({count})
                </Button>
              );
            })}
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
            <EmptyState title={`No ${partInfo ? partInfo.heading.toLowerCase() : `${label(LANGUAGES, language)} questions`} for ${chosen}`}>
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
