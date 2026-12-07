import { useLayoutEffect, useRef, useState } from "react";
import { DifficultyBadge } from "./ui.jsx";

// Printable area of an A4 page with the @page margins in index.css (16 mm top/bottom, 15 mm sides).
const PRINT_WIDTH = "180mm";
const PAGE_HEIGHT = (265 * 96) / 25.4; // px
const MIN_ZOOM = 0.7; // smallest text still comfortable to read
const MAX_ZOOM = 1.3; // a short paper is enlarged to fill its pages ...
const MAX_GAP = 80; // ... with at most this much extra space between questions (px)
const MAX_SECTION_GAP = 600; // then more space between sections (Q.1, Q.2 ...), up to this (px)

/**
 * Scales the paper (CSS zoom) so it fills `pages` A4 pages: larger text when there are few
 * questions, smaller when there are many. Returns the ref for the content and the fit found.
 */
function useFitToPages(pages, deps) {
  const ref = useRef(null);
  const [fit, setFit] = useState(null);
  useLayoutEffect(() => {
    const element = ref.current;
    if (!element || !pages) return undefined;
    let cancelled = false;
    const run = () => {
      if (cancelled) return;
      // Pages as printing makes them: blocks (marked data-block) are never split, so a block that
      // doesn't fit the rest of a page starts the next one; a block marked "with-next" (a section
      // heading) stays with the block after it.
      let sectionGap = 0;
      const pagesAt = (zoom, gap) => {
        element.style.zoom = String(zoom);
        // Zoom scales the width too: narrow the box so the zoomed paper is still exactly
        // the printable width (a wider one makes the browser shrink the whole print).
        element.style.width = `calc(${PRINT_WIDTH} / ${zoom})`;
        element.style.setProperty("--question-gap", `${gap}px`);
        element.style.setProperty("--section-gap", `${sectionGap}px`);
        const blocks = [...element.querySelectorAll("[data-block]")];
        const top = element.getBoundingClientRect().top;
        const bottom = element.getBoundingClientRect().bottom;
        const edges = blocks.map(
          (block) => block.getBoundingClientRect().top - top,
        );
        let pageCount = 1;
        let used = 0;
        let carry = 0; // a heading waiting to go with the next block
        blocks.forEach((block, index) => {
          const height =
            (index + 1 < blocks.length ? edges[index + 1] : bottom - top) -
            edges[index];
          if (block.dataset.block === "with-next") {
            carry += height;
            return;
          }
          const piece = carry + height;
          carry = 0;
          if (used > 0 && used + piece > PAGE_HEIGHT) {
            pageCount += 1;
            used = piece;
          } else used += piece;
        });
        return pageCount;
      };
      const fits = (zoom, gap) => pagesAt(zoom, gap) <= pages;
      const search = (ok, low, high) => {
        for (let step = 0; step < 12; step += 1) {
          const middle = (low + high) / 2;
          if (ok(middle)) low = middle;
          else high = middle;
        }
        return low;
      };
      let zoom = MIN_ZOOM;
      let gap = 0;
      // A paper fills its pages: a short one grows (text first, then a little space between
      // questions); a long one shrinks just enough for the whole paper to fit.
      if (fits(MAX_ZOOM, 0)) {
        zoom = MAX_ZOOM;
        gap = fits(MAX_ZOOM, MAX_GAP)
          ? MAX_GAP
          : search((g) => fits(MAX_ZOOM, g), 0, MAX_GAP);
        if (gap === MAX_GAP && pagesAt(zoom, gap) < pages) {
          // Still short: separate the sections more, as a board paper does.
          const sectionFits = (value) => {
            sectionGap = value;
            return fits(zoom, gap);
          };
          sectionGap = sectionFits(MAX_SECTION_GAP)
            ? MAX_SECTION_GAP
            : search(sectionFits, 0, MAX_SECTION_GAP);
        }
      } else if (fits(1, 0)) {
        zoom = search((z) => fits(z, 0), 1, MAX_ZOOM);
      } else if (fits(MIN_ZOOM, 0)) {
        zoom = search((z) => fits(z, 0), MIN_ZOOM, MAX_ZOOM);
      }
      setFit({ zoom, gap, sectionGap, pages: pagesAt(zoom, gap) });
    };
    run();
    // Fonts (Poppins, Devanagari) change line heights when they arrive: fit again then.
    document.fonts?.ready.then(run);
    return () => {
      cancelled = true;
    };
  }, deps); // eslint-disable-line react-hooks/exhaustive-deps
  return [ref, fit];
}

const TEXT = {
  en: {
    time: "Time",
    hours: "hrs",
    minutes: "min",
    marks: "Total Marks",
    instructions: "General instructions",
    m: "marks",
    m1: "mark",
  },
  mr: {
    time: "वेळ",
    hours: "तास",
    minutes: "मिनिटे",
    marks: "एकूण गुण",
    instructions: "सूचना",
    m: "गुण",
    m1: "गुण",
  },
};

function duration(minutes, t) {
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return [
    hours ? `${hours} ${t.hours}` : "",
    rest ? `${rest} ${t.minutes}` : "",
  ]
    .filter(Boolean)
    .join(" ");
}

/**
 * A printable question paper. `content` holds the title, instructions and
 * sections in the language shown (the original or its Marathi translation).
 */
export default function PaperDocument({
  paper,
  content,
  language,
  showDifficulty,
}) {
  const t = TEXT[language] || TEXT.en;
  const [fitRef, fit] = useFitToPages(paper.pages, [
    paper,
    content,
    language,
    showDifficulty,
  ]);
  let number = 0;
  return (
    <article
      className={`print-area mx-auto overflow-x-auto bg-white px-4 py-8 print:overflow-visible print:p-0 ${paper.pages ? "" : "max-w-3xl sm:px-10"}`}
      lang={language}
    >
      {paper.pages > 0 && fit && (
        <p
          className={`mx-auto mb-4 text-center text-xs print:hidden ${fit.pages > paper.pages ? "font-medium text-red-600" : "text-slate-500"}`}
        >
          {fit.pages > paper.pages
            ? `This paper needs ${fit.pages} pages even with small text (planned: ${paper.pages}). Remove some questions or choose fewer lessons.`
            : `Laid out on ${fit.pages} of ${paper.pages} A4 pages (text at ${Math.round(fit.zoom * 100)}%).`}
        </p>
      )}
      <div
        ref={fitRef}
        style={
          paper.pages ? { width: PRINT_WIDTH, margin: "0 auto" } : undefined
        }
      >
        {paper.pages > 0 && (
          <div className="mb-3 flex justify-between text-xs font-semibold uppercase tracking-[0.08em] text-slate-700">
            <span>Seat No. __________________</span>
            <span>{paper.pages ? `(Pages ${paper.pages})` : ""}</span>
          </div>
        )}
        <header className="text-center" data-block="">
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-slate-500">
            {paper.board} · {paper.subject}
          </p>
          <h1 className="mt-2 text-2xl font-bold text-slate-900">
            {content.title}
          </h1>
          {(paper.paper_type || paper.medium_label) && (
            <p className="mt-1 text-sm font-medium text-slate-600">
              {[
                paper.paper_type?.label,
                paper.medium_label && `${paper.medium_label} medium`,
              ]
                .filter(Boolean)
                .join(" · ")}
            </p>
          )}
        </header>
        <div
          className="mt-4 flex justify-between border-y-2 border-slate-900 py-2 text-sm font-semibold text-slate-900"
          data-block=""
        >
          <span>
            {t.time}: {duration(paper.duration_minutes, t)}
          </span>
          <span>
            {t.marks}: {paper.total_marks}
          </span>
        </div>

        {content.general_instructions?.length > 0 && (
          <div className="mt-4 text-sm leading-6 text-slate-800" data-block="">
            <p className="font-semibold">{t.instructions}:</p>
            <ol className="ml-5 list-decimal">
              {content.general_instructions.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ol>
          </div>
        )}

        {content.sections.map((section, sectionIndex) => {
          const sectionMarks = section.questions.reduce(
            (sum, q) => sum + q.marks,
            0,
          );
          return (
            <section
              className="mt-7"
              key={`${section.title}-${sectionIndex}`}
              style={
                sectionIndex
                  ? { paddingTop: "var(--section-gap, 0px)" }
                  : undefined
              }
            >
              <div
                className="flex items-baseline justify-between gap-4 break-after-avoid"
                data-block="with-next"
              >
                <h2 className="text-base font-bold text-slate-900">
                  {section.title}
                </h2>
                <span className="shrink-0 text-sm font-semibold text-slate-700">
                  [{sectionMarks}]
                </span>
              </div>
              {section.instructions && (
                <p className="mt-0.5 text-sm italic text-slate-600">
                  {section.instructions}
                </p>
              )}
              <ol className="mt-3 space-y-3">
                {section.questions.map((question) => {
                  number += 1;
                  return (
                    <li
                      className="flex gap-3 break-inside-avoid text-[15px] leading-7"
                      data-block=""
                      key={question.id}
                      style={{ paddingBottom: "var(--question-gap, 0px)" }}
                    >
                      <span className="w-7 shrink-0 text-right font-semibold">
                        {number}.
                      </span>
                      <div className="min-w-0 flex-1">
                        <p className="whitespace-pre-line text-slate-900">
                          {question.text}
                        </p>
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
      </div>
    </article>
  );
}

const KEY_TEXT = {
  en: {
    key: "Answer key",
    source: "Answers from the Navneet guide",
    missing: "Answer not found in the Navneet guide.",
  },
  mr: {
    key: "उत्तरसूची",
    source: "उत्तरे नवनीत मार्गदर्शकातून",
    missing: "नवनीत मार्गदर्शकात उत्तर सापडले नाही.",
  },
};

/** The paper's answer key, numbered like the paper. Answers come from the Navneet guide. */
export function AnswerKeyDocument({ paper, content, language }) {
  const t = TEXT[language] || TEXT.en;
  const k = KEY_TEXT[language] || KEY_TEXT.en;
  // The answers of the version shown; a translation made before answers were translated falls back to the original.
  const original = new Map(
    paper.sections.flatMap((section) =>
      section.questions.map((q) => [q.id, q.answer]),
    ),
  );
  let number = 0;
  return (
    <article
      className="print-area mx-auto max-w-3xl bg-white px-6 py-8 sm:px-10 print:max-w-none print:p-0"
      lang={language}
    >
      {paper.pages > 0 && (
        <div className="mb-3 flex justify-between text-xs font-semibold uppercase tracking-[0.08em] text-slate-700">
          <span>{language === "mr" ? "आसन क्रमांक: __________________" : "Seat No. __________________"}</span>
          <span>{language === "mr" ? `पाने: ${paper.pages}` : `(Pages ${paper.pages})`}</span>
        </div>
      )}
      <header className="border-b-2 border-slate-900 pb-3 text-center">
        <p className="text-xs font-semibold uppercase tracking-[0.18em] text-slate-500">
          {paper.board} · {paper.subject}
        </p>
        <h1 className="mt-2 text-2xl font-bold text-slate-900">
          {content.title} – {k.key}
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          {[
            paper.paper_type?.label,
            `${t.marks}: ${paper.total_marks}`,
            k.source,
          ]
            .filter(Boolean)
            .join(" · ")}
        </p>
      </header>
      {content.sections.map((section, sectionIndex) => {
        const sectionMarks = section.questions.reduce((sum, question) => sum + question.marks, 0);
        return (
            <section className="mt-6" key={`${section.title}-${sectionIndex}`}>
              <div className="flex items-baseline justify-between border-b border-slate-300 pb-1">
                <h2 className="break-after-avoid text-base font-bold text-slate-900">
                  {section.title}
                </h2>
                <span className="shrink-0 text-sm font-semibold text-slate-700">[{sectionMarks}]</span>
              </div>
              {section.instructions && (
                <p className="mt-1 text-sm italic text-slate-600">{section.instructions}</p>
              )}
              <ol className="mt-3 space-y-4">
                {section.questions.map((question) => {
                  number += 1;
                  const answer = question.answer || original.get(question.id);
                  return (
                    <li
                      className="flex gap-3 break-inside-avoid text-[15px] leading-7"
                      key={question.id}
                    >
                      <span className="w-8 shrink-0 text-right font-semibold">
                        {number}.
                      </span>
                      <div className="min-w-0 flex-1">
                        <p className="whitespace-pre-line font-medium text-slate-800">
                          {question.text}
                        </p>
                        <p className="mt-1 whitespace-pre-line rounded-md bg-slate-50 px-3 py-2 text-slate-900 ring-1 ring-slate-200">
                          {answer ? answer : <span className="italic text-slate-400">{k.missing}</span>}
                        </p>
                      </div>
                      <span className="shrink-0 text-sm font-medium text-slate-600">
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
