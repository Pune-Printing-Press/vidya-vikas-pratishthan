import { useState } from "react";
import { api } from "../lib/api.js";
import { BANK_PARTS, BOARDS, DIFFICULTIES, LANGUAGES, label } from "../lib/constants.js";

function QuestionEditor({ question, onChanged }) {
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(question.text);
  const [busy, setBusy] = useState(false);

  async function save(changes) {
    setBusy(true);
    try {
      await api(`/questions/${question.id}`, { method: "PATCH", body: changes });
      setEditing(false);
      await onChanged();
    } catch (error) {
      window.alert(error.message);
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (!window.confirm("Delete this question from the question bank?")) return;
    setBusy(true);
    try {
      await api(`/questions/${question.id}`, { method: "DELETE" });
      await onChanged();
    } catch (error) {
      window.alert(error.message);
      setBusy(false);
    }
  }

  const current = DIFFICULTIES.find((d) => d.id === question.difficulty) || DIFFICULTIES[1];
  return (
    <div className="mt-1 print:hidden">
      {editing ? (
        <div className="space-y-2">
          <textarea
            className="block w-full rounded-lg border border-slate-300 p-2 text-sm outline-none focus:border-brand focus:ring-2 focus:ring-brand/15"
            onChange={(e) => setText(e.target.value)}
            rows={Math.min(8, text.split("\n").length + 1)}
            value={text}
          />
          <div className="flex gap-2">
            <button className="text-xs font-semibold text-brand" disabled={busy} onClick={() => save({ text })} type="button">
              Save
            </button>
            <button className="text-xs text-slate-500" onClick={() => setEditing(false)} type="button">
              Cancel
            </button>
          </div>
        </div>
      ) : (
        <div className="flex flex-wrap items-center gap-3 text-xs">
          <select
            aria-label="Difficulty"
            className={`rounded-full px-2 py-0.5 font-semibold ring-1 ring-inset ${current.badge}`}
            disabled={busy}
            onChange={(e) => save({ difficulty: e.target.value })}
            value={question.difficulty}
          >
            {DIFFICULTIES.map((d) => (
              <option key={d.id} value={d.id}>
                {d.label}
              </option>
            ))}
          </select>
          {(question.question_type === "map" || question.question_type === "graph") && (
            <span className="rounded-full bg-sky-50 px-2 py-0.5 font-semibold text-sky-700 ring-1 ring-inset ring-sky-200">
              {question.question_type === "map" ? "Map" : "Graph"}
            </span>
          )}
          {question.needs_figure && (
            <span className="text-slate-500" title="Papers can't print the textbook's figure, so this question is not used in papers.">
              Needs the textbook figure · not used in papers
            </span>
          )}
          {question.marks > 0 && <span className="text-slate-500">{question.marks} marks</span>}
          {question.origin === "model_paper" && <span className="text-slate-500">From model paper</span>}
          {question.page && <span className="text-slate-400">PDF page {question.page}</span>}
          <button className="text-slate-500 hover:text-brand" onClick={() => setEditing(true)} type="button">
            Edit
          </button>
          <button className="text-slate-500 hover:text-red-700" disabled={busy} onClick={remove} type="button">
            Delete
          </button>
        </div>
      )}
    </div>
  );
}

function QuestionList({ questions, heading, onChanged }) {
  if (!questions.length) return null;
  return (
    <div className="mt-4">
      {heading && <h4 className="mb-2 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">{heading}</h4>}
      <ol className="space-y-2.5">
        {questions.map((question, index) => (
          <li className="flex gap-3 break-inside-avoid text-[15px] leading-7" key={question.id}>
            <span className="w-7 shrink-0 text-right font-semibold text-slate-500">{index + 1}.</span>
            <div className="min-w-0 flex-1">
              <p className="whitespace-pre-line text-slate-900">{question.text}</p>
              {onChanged && <QuestionEditor onChanged={onChanged} question={question} />}
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}

/**
 * A printable, lesson-wise question bank. `parts` picks which lists to show ("textbook", "guide",
 * "pyq"); lessons with none of them are left out. Pass `onChanged` to allow editing.
 */
export function lessonName(lesson, language = "en") {
  const number = lesson.lesson_number ? `${language === "mr" ? "पाठ" : "Lesson"} ${lesson.lesson_number}: ` : "";
  return `${number}${lesson.lesson_title}`;
}

export function lessonId(lesson) {
  return `${lesson.lesson_number}|${lesson.lesson_title}`;
}

export default function QuestionBankDocument({
  title,
  board,
  subject,
  language,
  lessons,
  parts = ["textbook", "guide", "pyq"],
  onChanged,
  onDownloadLesson,
}) {
  const shown = BANK_PARTS.filter((part) => parts.includes(part.id));
  const visible = lessons.filter((lesson) => shown.some((part) => (lesson[part.id] || []).length));
  const headed = shown.length > 1;
  return (
    <article className="print-area mx-auto max-w-3xl bg-white px-6 py-8 sm:px-10 print:max-w-none print:p-0" lang={language === "mr" ? "mr" : "en"}>
      <header className="border-b-2 border-slate-900 pb-4 text-center">
        <p className="text-xs font-semibold uppercase tracking-[0.18em] text-slate-500">Vidya Vikas Pratishthan</p>
        <h1 className="mt-2 text-2xl font-bold text-slate-900">{title}</h1>
        <p className="mt-1 text-sm text-slate-600">
          {label(BOARDS, board)} · {subject} · {label(LANGUAGES, language)} medium
        </p>
      </header>

      {visible.map((lesson) => (
        <section className="mt-8" key={`${lesson.lesson_number}-${lesson.lesson_title}`}>
          <div className="flex items-end justify-between gap-3 border-b border-slate-300 pb-1.5">
            <h2 className="break-after-avoid text-lg font-bold text-slate-900">{lessonName(lesson, language)}</h2>
            {onDownloadLesson && (
              <div className="flex shrink-0 flex-wrap items-center justify-end gap-1 text-xs print:hidden">
                <span className="font-semibold text-slate-500">PDF:</span>
                {[{ id: "all", label: "All" }, ...BANK_PARTS]
                  .filter((part) =>
                    part.id === "all"
                      ? BANK_PARTS.filter((item) => (lesson[item.id] || []).length).length > 1
                      : (lesson[part.id] || []).length,
                  )
                  .map((part) => (
                    <button
                      className="rounded-md px-2 py-1 font-semibold text-brand ring-1 ring-inset ring-slate-300 hover:bg-blue-50"
                      key={part.id}
                      onClick={() => onDownloadLesson(lesson, part.id)}
                      title={`Download ${part.id === "all" ? "all questions" : part.heading.toLowerCase()} of this lesson as a PDF`}
                      type="button"
                    >
                      {part.label}
                    </button>
                  ))}
              </div>
            )}
          </div>
          {shown.map((part) => (
            <QuestionList
              heading={headed && (lesson[part.id] || []).length ? (language === "mr" ? part.headingMr : part.heading) : ""}
              key={part.id}
              onChanged={onChanged}
              questions={lesson[part.id] || []}
            />
          ))}
        </section>
      ))}
    </article>
  );
}
