import { useState } from "react";
import PaperDocument from "../components/PaperDocument.jsx";
import { Alert, Button, Card, EmptyState, Field, Segmented, inputClass } from "../components/ui.jsx";
import { api, withQuery } from "../lib/api.js";
import { BOARDS, DIFFICULTIES, LANGUAGES } from "../lib/constants.js";
import { useLoad, useSubjects } from "../lib/hooks.js";
import { printDocument } from "../lib/print.js";
import { TRANSLATOR_HELP, createMarathiTranslator, translatePaper, translatorSupported } from "../lib/translate.js";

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

/**
 * Splits `total` questions by percentages, rounding so the parts add up to the total
 * (largest remainder first). Returns {easy, medium, hard}.
 */
function countsFromPercent(total, percent) {
  const exact = DIFFICULTIES.map((d) => ({ id: d.id, value: (total * (Number(percent[d.id]) || 0)) / 100 }));
  const counts = Object.fromEntries(exact.map((part) => [part.id, Math.floor(part.value)]));
  let left = total - Object.values(counts).reduce((sum, n) => sum + n, 0);
  for (const part of [...exact].sort((a, b) => (b.value % 1) - (a.value % 1))) {
    if (left <= 0) break;
    if (part.value > 0) {
      counts[part.id] += 1;
      left -= 1;
    }
  }
  return counts;
}

function CreatePaper({ navigate }) {
  const [board, setBoard] = useState("");
  const [subject, setSubject] = useState("");
  const [language, setLanguage] = useState("en");
  const [totalQuestions, setTotalQuestions] = useState("20");
  const [percent, setPercent] = useState({ easy: "30", medium: "50", hard: "20" });
  const [title, setTitle] = useState("");
  const [duration, setDuration] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const subjects = useSubjects(board || "SSC");
  const stats = useLoad(
    () => (board && subject ? api(withQuery("/question-bank", { board, subject, language })) : Promise.resolve(null)),
    [board, subject, language],
  );
  const available = stats.data?.counts;
  const percentTotal = DIFFICULTIES.reduce((sum, d) => sum + (Number(percent[d.id]) || 0), 0);
  const total = Math.max(0, Math.floor(Number(totalQuestions) || 0));
  const counts = countsFromPercent(total, percent);
  const short = available ? DIFFICULTIES.filter((d) => counts[d.id] > available[d.id]) : [];
  const ready = total > 0 && percentTotal === 100 && !short.length;

  function chooseBoard(id) {
    setBoard(id);
    setSubject("");
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    if (!total) return setError("Enter the total number of questions.");
    if (percentTotal !== 100) return setError(`The percentages add up to ${percentTotal}%. Make them add up to 100%.`);
    if (short.length) {
      return setError(
        short.map((d) => `${d.label}: ${counts[d.id]} needed, ${available[d.id]} available`).join(". ") +
          ". Lower the total or change the percentages.",
      );
    }
    setBusy(true);
    try {
      const paper = await api("/papers", {
        method: "POST",
        body: {
          board,
          subject,
          language,
          easy: counts.easy,
          medium: counts.medium,
          hard: counts.hard,
          title,
          duration_minutes: Number(duration) || 0,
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
        <Step number="1" title="Choose the board">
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
        </Step>

        <Step disabled={!board} number="2" title="Choose the subject">
          {board && !subjects.length ? (
            <EmptyState title={`No ${board} subjects yet`}>Upload a textbook or guide for this board first.</EmptyState>
          ) : (
            <div className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_auto]">
              <Field label="Subject">
                <select className={inputClass} onChange={(e) => setSubject(e.target.value)} required value={subject}>
                  <option value="">Select a subject</option>
                  {subjects.map((item) => (
                    <option key={item}>{item}</option>
                  ))}
                </select>
              </Field>
              <Field hint="Questions are taken from books in this language." label="Paper language">
                <Segmented name="Paper language" onChange={setLanguage} options={LANGUAGES} value={language} />
              </Field>
            </div>
          )}
          {stats.data && (
            <p className="mt-3 text-sm text-slate-500">
              {stats.data.model_paper
                ? `The layout will follow “${stats.data.model_paper.title}” from ${stats.data.model_paper.source_name}.`
                : "No model question paper is saved for this subject yet: questions will be grouped by difficulty."}
            </p>
          )}
          <Alert>{stats.error}</Alert>
        </Step>

        <Step disabled={!board || !subject} number="3" title="How many questions, and what share of each level?">
          <div className="grid gap-4 sm:grid-cols-4">
            <Field
              hint={
                available
                  ? `${stats.data.total} usable${stats.data.needs_figure ? ` (${stats.data.needs_figure} need a textbook figure)` : ""}`
                  : undefined
              }
              label="Total questions"
            >
              <input
                className={inputClass}
                inputMode="numeric"
                max="200"
                min="1"
                onChange={(e) => setTotalQuestions(e.target.value)}
                type="number"
                value={totalQuestions}
              />
            </Field>
            {DIFFICULTIES.map((d) => {
              const tooFew = available && counts[d.id] > available[d.id];
              return (
                <Field
                  hint={
                    <span className={tooFew ? "font-medium text-red-600" : undefined}>
                      = {counts[d.id]} question{counts[d.id] === 1 ? "" : "s"}
                      {available ? ` · ${available[d.id]} available` : ""}
                    </span>
                  }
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
                    <span className="pointer-events-none absolute inset-y-0 right-3 flex items-center text-sm text-slate-400">
                      %
                    </span>
                  </div>
                </Field>
              );
            })}
          </div>
          <p className={`mt-3 text-sm ${percentTotal === 100 ? "text-slate-500" : "font-medium text-red-600"}`}>
            Percentages add up to {percentTotal}%{percentTotal === 100 ? "." : " (they must add up to 100%)."}
          </p>
          <div className="mt-4 grid gap-4 sm:grid-cols-[minmax(0,1fr)_12rem]">
            <Field label="Paper title (optional)">
              <input
                className={inputClass}
                maxLength={120}
                onChange={(e) => setTitle(e.target.value)}
                placeholder={board && subject ? `${board} ${subject} Question Paper` : ""}
                value={title}
              />
            </Field>
            <Field hint="Default: from the model paper" label="Time in minutes (optional)">
              <input
                className={inputClass}
                inputMode="numeric"
                max="600"
                min="0"
                onChange={(e) => setDuration(e.target.value)}
                type="number"
                value={duration}
              />
            </Field>
          </div>
        </Step>

        <Alert>{error}</Alert>
        <div className="flex flex-wrap items-center gap-3">
          <Button busy={busy} disabled={!board || !subject || !ready} type="submit">
            {busy ? "Creating paper…" : `Create paper (${total} questions)`}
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
  const [translating, setTranslating] = useState("");
  const [translateError, setTranslateError] = useState("");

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
          <Button onClick={() => printDocument(`${content.title}${shown === "mr" ? " (Marathi)" : ""}`)}>
            Download PDF
          </Button>
        </div>
      </div>
      {note && <Alert tone="info">{note}</Alert>}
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
        <PaperDocument content={content} language={shown} paper={paper} showDifficulty={showDifficulty} />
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
