import { DifficultyBadge } from "./ui.jsx";

const TEXT = {
  en: { time: "Time", hours: "hrs", minutes: "min", marks: "Total Marks", instructions: "General instructions", m: "marks", m1: "mark" },
  mr: { time: "वेळ", hours: "तास", minutes: "मिनिटे", marks: "एकूण गुण", instructions: "सूचना", m: "गुण", m1: "गुण" },
};

function duration(minutes, t) {
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return [hours ? `${hours} ${t.hours}` : "", rest ? `${rest} ${t.minutes}` : ""].filter(Boolean).join(" ");
}

/**
 * A printable question paper. `content` holds the title, instructions and
 * sections in the language shown (the original or its Marathi translation).
 */
export default function PaperDocument({ paper, content, language, showDifficulty }) {
  const t = TEXT[language] || TEXT.en;
  let number = 0;
  return (
    <article className="print-area mx-auto max-w-3xl bg-white px-6 py-8 sm:px-10 print:max-w-none print:p-0" lang={language}>
      <header className="text-center">
        <p className="text-xs font-semibold uppercase tracking-[0.18em] text-slate-500">
          {paper.board} · {paper.subject}
        </p>
        <h1 className="mt-2 text-2xl font-bold text-slate-900">{content.title}</h1>
        {(paper.paper_type || paper.medium_label) && (
          <p className="mt-1 text-sm font-medium text-slate-600">
            {[paper.paper_type?.label, paper.medium_label && `${paper.medium_label} medium`].filter(Boolean).join(" · ")}
          </p>
        )}
      </header>
      <div className="mt-4 flex justify-between border-y-2 border-slate-900 py-2 text-sm font-semibold text-slate-900">
        <span>
          {t.time}: {duration(paper.duration_minutes, t)}
        </span>
        <span>
          {t.marks}: {paper.total_marks}
        </span>
      </div>

      {content.general_instructions?.length > 0 && (
        <div className="mt-4 text-sm leading-6 text-slate-800">
          <p className="font-semibold">{t.instructions}:</p>
          <ol className="ml-5 list-decimal">
            {content.general_instructions.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ol>
        </div>
      )}

      {content.sections.map((section, sectionIndex) => {
        const sectionMarks = section.questions.reduce((sum, q) => sum + q.marks, 0);
        return (
          <section className="mt-7" key={`${section.title}-${sectionIndex}`}>
            <div className="flex items-baseline justify-between gap-4 break-after-avoid">
              <h2 className="text-base font-bold text-slate-900">{section.title}</h2>
              <span className="shrink-0 text-sm font-semibold text-slate-700">[{sectionMarks}]</span>
            </div>
            {section.instructions && <p className="mt-0.5 text-sm italic text-slate-600">{section.instructions}</p>}
            <ol className="mt-3 space-y-3">
              {section.questions.map((question) => {
                number += 1;
                return (
                  <li className="flex gap-3 break-inside-avoid text-[15px] leading-7" key={question.id}>
                    <span className="w-7 shrink-0 text-right font-semibold">{number}.</span>
                    <div className="min-w-0 flex-1">
                      <p className="whitespace-pre-line text-slate-900">{question.text}</p>
                      {showDifficulty && (
                        <div className="mt-1">
                          <DifficultyBadge difficulty={question.difficulty} />
                        </div>
                      )}
                    </div>
                    <span className="shrink-0 text-sm text-slate-600">
                      ({question.marks} {question.marks === 1 ? t.m1 : t.m})
                    </span>
                  </li>
                );
              })}
            </ol>
          </section>
        );
      })}
    </article>
  );
}

const KEY_TEXT = {
  en: { key: "Answer key", source: "Answers from the Navneet guide", missing: "Answer not found in the Navneet guide." },
  mr: { key: "उत्तरसूची", source: "उत्तरे नवनीत मार्गदर्शकातून", missing: "नवनीत मार्गदर्शकात उत्तर सापडले नाही." },
};

/** The paper's answer key, numbered like the paper. Answers come from the Navneet guide. */
export function AnswerKeyDocument({ paper, content, language }) {
  const t = TEXT[language] || TEXT.en;
  const k = KEY_TEXT[language] || KEY_TEXT.en;
  // The answers of the version shown; a translation made before answers were translated falls back to the original.
  const original = new Map(paper.sections.flatMap((section) => section.questions.map((q) => [q.id, q.answer])));
  let number = 0;
  return (
    <article className="print-area mx-auto max-w-3xl bg-white px-6 py-8 sm:px-10 print:max-w-none print:p-0" lang={language}>
      <header className="border-b-2 border-slate-900 pb-3 text-center">
        <p className="text-xs font-semibold uppercase tracking-[0.18em] text-slate-500">
          {paper.board} · {paper.subject}
        </p>
        <h1 className="mt-2 text-2xl font-bold text-slate-900">
          {content.title} – {k.key}
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          {[paper.paper_type?.label, `${t.marks}: ${paper.total_marks}`, k.source].filter(Boolean).join(" · ")}
        </p>
      </header>
      {content.sections.map((section, sectionIndex) => (
        <section className="mt-6" key={`${section.title}-${sectionIndex}`}>
          <h2 className="break-after-avoid text-base font-bold text-slate-900">{section.title}</h2>
          <ol className="mt-2 space-y-3">
            {section.questions.map((question) => {
              number += 1;
              const answer = question.answer || original.get(question.id);
              return (
                <li className="flex gap-3 break-inside-avoid text-[15px] leading-7" key={question.id}>
                  <span className="w-7 shrink-0 text-right font-semibold">{number}.</span>
                  <div className="min-w-0 flex-1">
                    <p className="text-sm text-slate-500">{question.text.split("\n")[0].slice(0, 140)}</p>
                    {answer ? (
                      <p className="whitespace-pre-line text-slate-900">{answer}</p>
                    ) : (
                      <p className="italic text-slate-400">{k.missing}</p>
                    )}
                  </div>
                  <span className="shrink-0 text-sm text-slate-600">
                    ({question.marks} {question.marks === 1 ? t.m1 : t.m})
                  </span>
                </li>
              );
            })}
          </ol>
        </section>
      ))}
    </article>
  );
}
