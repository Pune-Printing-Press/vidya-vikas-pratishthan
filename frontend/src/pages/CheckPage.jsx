import { useState } from "react";
import { Alert, Card, EmptyState, Field, GradeSelect, Segmented } from "../components/ui.jsx";
import { api, withQuery } from "../lib/api.js";
import { BANK_PARTS, BOARDS, LANGUAGES, gradeLabel, label } from "../lib/constants.js";
import { useGrade, useLoad } from "../lib/hooks.js";

/** The medium rule: the English and Marathi editions of a textbook or guide are translations, so
 * every lesson must give the same number of questions in each, and lessons run 1, 2, 3 … without
 * gaps. The server checks every board and subject the same way (GET /api/medium-check). */

function StatusBadge({ part }) {
  const [text, style] = !part.compared
    ? ["Only one medium uploaded", "bg-slate-100 text-slate-600 ring-slate-200"]
    : part.matched
      ? ["Equal", "bg-green-50 text-green-700 ring-green-200"]
      : [
          [
            part.mismatched_lessons && `${part.mismatched_lessons} lessons differ`,
            part.missing_lessons.length && `lesson ${part.missing_lessons.join(", ")} missing`,
          ]
            .filter(Boolean)
            .join(" · "),
          "bg-red-50 text-red-700 ring-red-200",
        ];
  return <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ring-1 ring-inset ${style}`}>{text}</span>;
}

function PartCheck({ part, onlyProblems, navigate }) {
  const info = BANK_PARTS.find((item) => item.id === part.part);
  const lessons = onlyProblems ? part.lessons.filter((lesson) => !lesson.matched) : part.lessons;
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-3">
        <h3 className="text-sm font-semibold text-slate-800">{info.label}</h3>
        <StatusBadge part={part} />
        <span className="text-xs text-slate-500">
          {part.mediums.map((code) => `${label(LANGUAGES, code)} ${part.totals[code]}`).join(" · ")}
        </span>
      </div>
      <p className="flex flex-wrap gap-x-3 gap-y-1 text-xs text-slate-500">
        {part.books.map((book) => (
          <button className="text-brand hover:underline" key={book.source_id} onClick={() => navigate(`bank/${book.source_id}`)} type="button">
            {label(LANGUAGES, book.language)}: {book.file_name}
            {book.status !== "ready" && " (incomplete)"}
          </button>
        ))}
      </p>
      {part.compared && lessons.length > 0 && (
        <div className="overflow-x-auto rounded-lg ring-1 ring-slate-200">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 text-left text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-3 py-2 font-semibold">Lesson</th>
                {part.mediums.map((code) => (
                  <th className="px-3 py-2 text-right font-semibold" key={code}>
                    {label(LANGUAGES, code)}
                  </th>
                ))}
                <th className="px-3 py-2 text-right font-semibold">Difference</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {lessons.map((lesson, index) => {
                const counts = part.mediums.map((code) => lesson.counts[code]);
                const title = lesson.titles.en || Object.values(lesson.titles)[0];
                return (
                  <tr className={lesson.matched ? "" : "bg-red-50/40"} key={`${lesson.lesson_number}-${index}`}>
                    <td className="px-3 py-2 text-slate-700">
                      {lesson.lesson_number ? `${lesson.lesson_number}. ` : "No lesson number: "}
                      {title}
                    </td>
                    {counts.map((count, i) => (
                      <td className="px-3 py-2 text-right tabular-nums" key={part.mediums[i]}>
                        {count}
                      </td>
                    ))}
                    <td className={`px-3 py-2 text-right font-semibold tabular-nums ${lesson.matched ? "text-green-700" : "text-red-700"}`}>
                      {lesson.matched ? "✓" : Math.max(...counts) - Math.min(...counts)}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export default function CheckPage({ navigate }) {
  const [board, setBoard] = useState("SSC");
  const [grade, setGrade] = useGrade();
  const [onlyProblems, setOnlyProblems] = useState(true);
  const { data, error, loading } = useLoad(() => api(withQuery("/medium-check", { board, grade })), [board, grade]);
  const subjects = data?.subjects || [];
  const problems = subjects.filter((subject) => subject.parts.some((part) => part.compared && !part.matched)).length;

  return (
    <div className="space-y-5">
      <Card>
        <div className="flex flex-wrap items-end justify-between gap-4">
          <Field label="Board">
            <Segmented name="Board" onChange={setBoard} options={BOARDS.map(({ id, label }) => ({ id, label }))} value={board} />
          </Field>
          <Field label="Standard">
            <GradeSelect className="w-36" onChange={setGrade} value={grade} />
          </Field>
          <label className="ml-auto flex items-center gap-2 text-sm text-slate-700">
            <input checked={onlyProblems} onChange={(e) => setOnlyProblems(e.target.checked)} type="checkbox" />
            Show only lessons that differ
          </label>
        </div>
        <p className="mt-4 text-sm leading-6 text-slate-500">
          The English and Marathi editions of a textbook or guide must give the same number of questions in every lesson, and
          lessons must run 1, 2, 3 … without gaps. A difference means questions were missed or wrongly split in one edition.
          Language subjects and question papers are not compared.
        </p>
      </Card>

      {error && <Alert>{error}</Alert>}
      {loading && !data && <p className="text-sm text-slate-500">Comparing mediums…</p>}
      {data && !subjects.length && <EmptyState title={`No ${board} ${gradeLabel(grade)} textbooks or guides yet`}>Upload them first.</EmptyState>}
      {data && subjects.length > 0 && (
        <Alert tone={problems ? "warning" : "success"}>
          {problems
            ? `${problems} of ${subjects.length} subjects have English and Marathi books that don't match yet.`
            : "Every subject with both mediums uploaded matches."}
        </Alert>
      )}
      {subjects.map((subject) => (
        <Card key={subject.subject} title={subject.subject}>
          <div className="space-y-6">
            {subject.parts
              .filter((part) => part.books.length)
              .map((part) => (
                <PartCheck key={part.part} navigate={navigate} onlyProblems={onlyProblems} part={part} />
              ))}
          </div>
        </Card>
      ))}
    </div>
  );
}
