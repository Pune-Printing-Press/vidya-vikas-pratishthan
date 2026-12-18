import { useEffect, useRef, useState } from "react";
import PaperDocument, { AnswerKeyDocument } from "../components/PaperDocument.jsx";
import { Alert, Button, Card, EmptyState, Field, GradeSelect, Segmented, inputClass } from "../components/ui.jsx";
import { api, withQuery } from "../lib/api.js";
import { BOARDS, DIFFICULTIES, LANGUAGES, gradeLabel, label } from "../lib/constants.js";
import { useGrade, useLoad, useSubjects } from "../lib/hooks.js";
import { MEDIUMS, NOT_IN_MEDIUM, bankLanguage, subjectName, subjectsFor } from "../lib/mediums.js";
import { printDocument } from "../lib/print.js";
import { TRANSLATOR_HELP, createMarathiTranslator, translatePaper, translatorSupported } from "../lib/translate.js";
import { downloadPaperAsWord } from "../lib/docx.js";

function Step({ number, title, children, disabled }) {
  return (
    <div className={disabled ? "pointer-events-none opacity-50" : ""}>
      <p className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-800">
        <span className="flex h-6 w-6 items-center justify-center rounded-full bg-brand text-xs text-white">{number}</span>
        {title}
      </p>
      {children}
    </div>
  );
}

const DEFAULT_MARKS = { easy: 1, medium: 2, hard: 4 };


function lessonQuestions(lesson) {
  return [...lesson.textbook, ...lesson.guide, ...(lesson.pyq || [])].filter((q) => !q.needs_figure);
}

function hours(minutes) {
  return `${minutes / 60} hour${minutes === 60 ? "" : "s"}`;
}

function CreatePaper({ navigate }) {
  const [board, setBoard] = useState("");
  const [grade, setGrade] = useGrade();
  const [subject, setSubject] = useState("");
  const [medium, setMedium] = useState("en");
  const [paperType, setPaperType] = useState("");
  const [chosenLessons, setChosenLessons] = useState([]);
  const [percent, setPercent] = useState({ easy: "30", medium: "50", hard: "20" });
  const [title, setTitle] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const subjects = useSubjects(board || "SSC", grade);
  const language = bankLanguage(medium, subject);
  // Marathi / Semi papers in English and Marathi; a language paper stays in its own language.
  const bilingual = medium === "mr" && language === "en" && !/english|marathi|hindi|sanskrit/i.test(subject);
  const stats = useLoad(
    () => (board && subject ? api(withQuery("/question-bank", { board, grade, subject, language })) : Promise.resolve(null)),
    [board, grade, subject, language],
  );
  const types = useLoad(() => (subject ? api(withQuery("/paper-types", { subject })) : Promise.resolve(null)), [subject]);
  const spec = types.data?.paper_types.find((item) => item.id === paperType);
  const readingMarks =
    types.data?.language_subject && spec?.marks === 80 ? 20 : 0;
  const questionMarks = spec ? spec.marks - readingMarks : 0;
  const lessons = (stats.data?.lessons || []).filter((lesson) => lesson.lesson_number && lessonQuestions(lesson).length);
  const fullPortion = Boolean(spec?.full_portion);
  const pool = lessons
    .filter((lesson) => fullPortion || chosenLessons.includes(lesson.lesson_number))
    .flatMap(lessonQuestions);
  const availableMarks = pool.reduce((sum, q) => sum + (q.marks || DEFAULT_MARKS[q.difficulty] || 2), 0);
  const percentTotal = DIFFICULTIES.reduce((sum, d) => sum + (Number(percent[d.id]) || 0), 0);
  const lessonsReady = fullPortion || chosenLessons.length > 0;
  const enough = !spec || availableMarks >= questionMarks;
  const ready = board && subject && spec && lessonsReady && percentTotal === 100 && enough && title.trim();

  function chooseBoard(id) {
    setBoard(id);
    setSubject("");
    setChosenLessons([]);
  }

  function chooseGrade(value) {
    setGrade(value);
    setSubject("");
    setChosenLessons([]);
  }

  function chooseSubject(value) {
    setSubject(value);
    setChosenLessons([]);
  }

  function chooseMedium(value) {
    setMedium(value);
    setChosenLessons([]);
    if (subject && NOT_IN_MEDIUM[value].includes(subject)) setSubject(""); // not taught in this medium
  }

  function toggleLesson(number) {
    setChosenLessons((current) => (current.includes(number) ? current.filter((n) => n !== number) : [...current, number]));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    if (!spec) return setError("Choose the paper type.");
    if (!lessonsReady) return setError("Choose the lessons this paper covers.");
    if (percentTotal !== 100) return setError(`The percentages add up to ${percentTotal}%. Make them add up to 100%.`);
    if (!title.trim()) return setError("Enter the paper title.");
    setBusy(true);
    try {
      const paper = await api("/papers", {
        method: "POST",
        body: {
          board,
          grade,
          subject,
          language,
          paper_type: paperType,
          lessons: fullPortion ? [] : chosenLessons,
          easy: Number(percent.easy) || 0,
          medium: Number(percent.medium) || 0,
          hard: Number(percent.hard) || 0,
          title,
          medium_label: label(MEDIUMS, medium),
          bilingual,
        },
      });
      navigate(`paper/${paper.paper_id}`, { note: paper.note });
    } catch (requestError) {
      setError(requestError.message);
      setBusy(false);
    }
  }

  return (
    <Card title="Create a question paper" description="Questions are picked at random from the subject's question bank.">
      <form className="space-y-8" onSubmit={handleSubmit}>
        <Step number="1" title="Choose the board and standard">
          <div className="grid gap-3 sm:grid-cols-2">
            {BOARDS.map((item) => (
              <button
                aria-pressed={board === item.id}
                className={`rounded-xl border p-5 text-left transition-colors ${
                  board === item.id ? "border-brand bg-blue-50 ring-1 ring-brand" : "border-slate-300 bg-white hover:border-slate-400"
                }`}
                key={item.id}
                onClick={() => chooseBoard(item.id)}
                type="button"
              >
                <span className="block text-lg font-bold text-slate-900">{item.label}</span>
                <span className="text-sm text-slate-500">{item.description}</span>
              </button>
            ))}
          </div>
          <div className="mt-4 max-w-xs">
            <Field label="Standard">
              <GradeSelect onChange={chooseGrade} value={grade} />
            </Field>
          </div>
        </Step>

        <Step disabled={!board} number="2" title="Choose the medium">
          <Field
            hint={
              medium === "mr"
                ? "Marathi and Semi-English: the paper is made in English and Marathi (the same questions in both)."
                : "The paper is made in English."
            }
            label="Medium"
          >
            <Segmented name="Medium" onChange={chooseMedium} options={MEDIUMS} value={medium} />
          </Field>
        </Step>

        <Step disabled={!board} number="3" title="Choose the subject">
          {board && !subjects.length ? (
            <EmptyState title={`No ${board} ${gradeLabel(grade)} subjects yet`}>Upload a textbook or guide for this board first.</EmptyState>
          ) : (
            <Field label={medium === "mr" ? "विषय (Subject)" : "Subject"}>
              <select className={inputClass} onChange={(e) => chooseSubject(e.target.value)} required value={subject}>
                <option value="">{medium === "mr" ? "विषय निवडा (Select a subject)" : "Select a subject"}</option>
                {subjectsFor(medium, subjects).map((item) => (
                  <option key={item} value={item}>
                    {subjectName(item, medium)}
                  </option>
                ))}
              </select>
            </Field>
          )}
          {stats.data && (
            <p className="mt-3 text-sm text-slate-500">
              {stats.data.total
                ? stats.data.model_paper
                  ? `The layout will follow “${stats.data.model_paper.title}”.`
                  : "No model question paper is saved for this subject yet: questions will be grouped by difficulty."
                : `No ${label(LANGUAGES, language)} questions are saved for ${subject} yet.`}
            </p>
          )}
          <Alert>{stats.error}</Alert>
        </Step>

        <Step disabled={!board || !subject} number="4" title="Choose the paper type">
          <div className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-end">
            <Field label="Paper type">
              <select className={inputClass} onChange={(e) => setPaperType(e.target.value)} required value={paperType}>
                <option value="">Select the paper type</option>
                {(types.data?.paper_types || []).map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.label}
                  </option>
                ))}
              </select>
            </Field>
            {spec && (
              <p className="rounded-lg bg-slate-50 px-4 py-2.5 text-sm font-semibold text-slate-800 ring-1 ring-slate-200">
                {spec.marks} marks · {hours(spec.minutes)}
              </p>
            )}
          </div>
          {types.data && (
            <p className="mt-2 text-xs text-slate-500">
              {types.data.language_subject
                ? "Language subject: class and unit tests are 40 marks, midterm and full portion 80 marks."
                : "Class and unit tests are 20 marks, midterm and full portion 40 marks."}{" "}
              20 marks: 1 hour · 40 marks: 2 hours · 80 marks: 3 hours.
            </p>
          )}
        </Step>

        {spec && !fullPortion && (
          <Step number="5" title="Choose the lessons">
            {lessons.length ? (
              <>
                <div className="mb-2 flex gap-3 text-sm">
                  <button className="font-semibold text-brand" onClick={() => setChosenLessons(lessons.map((l) => l.lesson_number))} type="button">
                    Select all
                  </button>
                  <button className="text-slate-500" onClick={() => setChosenLessons([])} type="button">
                    Clear
                  </button>
                  <span className="text-slate-500">{chosenLessons.length} chosen</span>
                </div>
                <div className="grid gap-2 sm:grid-cols-2">
                  {lessons.map((lesson) => (
                    <label
                      className={`flex cursor-pointer items-start gap-3 rounded-lg border p-3 text-sm ${
                        chosenLessons.includes(lesson.lesson_number) ? "border-brand bg-blue-50" : "border-slate-200 bg-white"
                      }`}
                      key={lesson.lesson_number}
                    >
                      <input
                        checked={chosenLessons.includes(lesson.lesson_number)}
                        className="mt-0.5"
                        onChange={() => toggleLesson(lesson.lesson_number)}
                        type="checkbox"
                      />
                      <span>
                        <span className="font-semibold text-slate-900">
                          {language === "mr" ? "पाठ" : "Lesson"} {lesson.lesson_number}:
                        </span>{" "}
                        {lesson.lesson_title}
                        <span className="block text-xs text-slate-500">{lessonQuestions(lesson).length} questions</span>
                      </span>
                    </label>
                  ))}
                </div>
              </>
            ) : (
              <EmptyState title="No lessons yet">Upload this subject's textbook in this medium first.</EmptyState>
            )}
          </Step>
        )}

        <Step disabled={!spec || !lessonsReady} number={spec && !fullPortion ? "6" : "5"} title="Share of easy, medium and difficult marks">
          <div className="grid gap-4 sm:grid-cols-3">
            {DIFFICULTIES.map((d) => (
              <Field
                hint={spec ? `≈ ${Math.round((questionMarks * (Number(percent[d.id]) || 0)) / 100)} question marks` : undefined}
                key={d.id}
                label={`${d.label} (%)`}
              >
                <div className="relative">
                  <input
                    className={`${inputClass} pr-8`}
                    inputMode="numeric"
                    max="100"
                    min="0"
                    onChange={(e) => setPercent({ ...percent, [d.id]: e.target.value })}
                    placeholder="0"
                    type="number"
                    value={percent[d.id]}
                  />
                  <span className="pointer-events-none absolute inset-y-0 right-3 flex items-center text-sm text-slate-400">%</span>
                </div>
              </Field>
            ))}
          </div>
          <p className={`mt-3 text-sm ${percentTotal === 100 ? "text-slate-500" : "font-medium text-red-600"}`}>
            Percentages add up to {percentTotal}%{percentTotal === 100 ? "." : " (they must add up to 100%)."}
          </p>
          {spec && lessonsReady && !enough && (
            <p className="mt-1 text-sm font-medium text-red-600">
              The chosen lessons have questions worth only {availableMarks} marks. Choose more lessons for the remaining {questionMarks} question marks.
            </p>
          )}
          {readingMarks > 0 && (
            <p className="mt-1 text-sm text-slate-500">
              The 80-mark language paper reserves 10 marks for an unseen passage and 10 for poetry; the selected questions fill the remaining {questionMarks} marks.
            </p>
          )}
          <div className="mt-4">
            <Field label="Paper title">
              <input
                className={inputClass}
                maxLength={120}
                onChange={(e) => setTitle(e.target.value)}
                placeholder={board && subject ? `e.g. ${board} ${subject} ${spec ? spec.label : "Question Paper"}` : ""}
                required
                value={title}
              />
            </Field>
          </div>
        </Step>

        <Alert>{error}</Alert>
        <div className="flex flex-wrap items-center gap-3">
          <Button busy={busy} disabled={!ready} type="submit">
            {busy ? "Creating paper…" : spec ? `Create paper (${spec.marks} marks, ${hours(spec.minutes)})` : "Create paper"}
          </Button>
        </div>
      </form>
    </Card>
  );
}

function ViewPaper({ paperId, navigate, note }) {
  const { data, error, loading, reload } = useLoad(() => api(`/papers/${paperId}`), [paperId]);
  const [view, setView] = useState(null);
  const [showDifficulty, setShowDifficulty] = useState(false);
  const [doc, setDoc] = useState("paper"); // "paper" or "answers": what is shown and downloaded
  const [translating, setTranslating] = useState("");
  const [translateError, setTranslateError] = useState("");
  const autoStarted = useRef(false);

  // A Marathi / Semi paper is wanted in both languages: make the Marathi version right away.
  useEffect(() => {
    if (!data?.bilingual || data.translations?.mr || autoStarted.current || !translatorSupported()) return;
    autoStarted.current = true;
    translate();
  }, [data]); // eslint-disable-line react-hooks/exhaustive-deps

  if (loading && !data) return <p className="text-sm text-slate-500">Loading question paper…</p>;
  if (error) return <Alert>{error}</Alert>;

  const paper = data;
  const hasMarathi = paper.language === "mr" || Boolean(paper.translations.mr);
  const shown = view || paper.language;
  const content = shown === paper.language ? paper : paper.translations[shown];

  async function translate() {
    setTranslateError("");
    setTranslating("Starting the translator…");
    try {
      const translator = await createMarathiTranslator(setTranslating);
      const translated = await translatePaper(translator, paper, (percent) => setTranslating(`Translating… ${percent}%`));
      translator.destroy?.();
      setTranslating("Saving…");
      await api(`/papers/${paperId}/translations/mr`, { method: "PUT", body: translated });
      await reload();
      setView("mr");
    } catch (requestError) {
      setTranslateError(requestError.message);
    } finally {
      setTranslating("");
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 print:hidden">
        <div className="flex flex-wrap items-center gap-2">
          <Button onClick={() => navigate("paper")} variant="secondary">
            New paper
          </Button>
          <Segmented
            name="Show"
            onChange={setDoc}
            options={[
              { id: "paper", label: "Question paper" },
              { id: "answers", label: "Answer key" },
            ]}
            value={doc}
          />
          {hasMarathi && paper.language === "en" && (
            <Segmented
              name="Show paper in"
              onChange={setView}
              options={[
                { id: "en", label: "English" },
                { id: "mr", label: "मराठी" },
              ]}
              value={shown}
            />
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="flex items-center gap-2 text-sm text-slate-600">
            <input checked={showDifficulty} onChange={(e) => setShowDifficulty(e.target.checked)} type="checkbox" />
            Show difficulty
          </label>
          {!hasMarathi && (
            <Button
              busy={Boolean(translating)}
              onClick={translate}
              title={translatorSupported() ? undefined : TRANSLATOR_HELP}
              variant="secondary"
            >
              {translating || "Translate to Marathi"}
            </Button>
          )}
          <Button
            onClick={() =>
              printDocument(`${content.title}${shown === "mr" ? " (Marathi)" : ""}${doc === "answers" ? " - Answer key" : ""}`)
            }
          >
            {doc === "answers" ? "Download answer key" : "Download PDF"}
          </Button>
          <Button
            onClick={() =>
              downloadPaperAsWord({
                paper,
                content,
                language: shown,
                showDifficulty,
                answerKey: doc === "answers",
              })
            }
            variant="secondary"
          >
            {doc === "answers" ? "Download answer key (Word)" : "Download Word"}
          </Button>
        </div>
      </div>
      {note && <Alert tone="info">{note}</Alert>}
      {paper.bilingual && (
        <p className="text-sm text-slate-600 print:hidden">
          {hasMarathi
            ? "Marathi / Semi paper: switch between English and मराठी above; each downloads as its own PDF, with its answer key."
            : "Marathi / Semi paper: the Marathi version is being made from the English paper…"}
        </p>
      )}
      <Alert>{translateError}</Alert>
      {!hasMarathi && !translatorSupported() && !translateError && (
        <p className="text-xs text-slate-500 print:hidden">{TRANSLATOR_HELP}</p>
      )}
      {translating && (
        <p className="text-xs text-slate-500 print:hidden">
          Machine translation: check the Marathi paper before printing.
        </p>
      )}
      <p className="text-sm text-slate-500 print:hidden">
        {paper.counts.easy} easy · {paper.counts.medium} medium · {paper.counts.hard} difficult · {paper.total_marks} marks
        {paper.pattern && ` · layout from “${paper.pattern.title}”`}
      </p>
      <div className="rounded-xl border border-slate-200 shadow-sm print:border-0 print:shadow-none">
        {doc === "answers" ? (
          <AnswerKeyDocument content={content} language={shown} paper={paper} />
        ) : (
          <PaperDocument content={content} language={shown} paper={paper} showDifficulty={showDifficulty} />
        )}
      </div>
    </div>
  );
}

export default function PaperPage({ param, navigate, state }) {
  return param ? (
    <ViewPaper navigate={navigate} note={state?.note} paperId={param} />
  ) : (
    <CreatePaper navigate={navigate} />
  );
}
