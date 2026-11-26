import { useEffect, useState } from "react";

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL || "/api";
const historyPageSize = 20;
const pageItems = [
  { id: "upload", label: "Add source document" },
  { id: "bank", label: "Question bank" },
  { id: "paper", label: "Question paper" },
  { id: "history", label: "Upload history" },
];

function getPageFromHash() {
  const page = window.location.hash.slice(1);
  return pageItems.some((item) => item.id === page) ? page : "upload";
}

function App() {
  const [activePage, setActivePage] = useState(getPageFromHash);
  const [health, setHealth] = useState({ state: "loading" });
  const [lesson, setLesson] = useState("");
  const [sourceType, setSourceType] = useState("textbook");
  const [language, setLanguage] = useState("eng");
  const [file, setFile] = useState(null);
  const [questions, setQuestions] = useState([]);
  const [sourceFilter, setSourceFilter] = useState("all");
  const [uploadMessage, setUploadMessage] = useState("");
  const [uploadError, setUploadError] = useState("");
  const [bankError, setBankError] = useState("");
  const [paperTitle, setPaperTitle] = useState("Practice Question Paper");
  const [paperQuestionCount, setPaperQuestionCount] = useState("10");
  const [paperMarks, setPaperMarks] = useState("1");
  const [paperDuration, setPaperDuration] = useState("60");
  const [paperMessage, setPaperMessage] = useState("");
  const [paperError, setPaperError] = useState("");
  const [history, setHistory] = useState([]);
  const [historyTotal, setHistoryTotal] = useState(0);
  const [historyPage, setHistoryPage] = useState(1);
  const [historyBusy, setHistoryBusy] = useState(false);
  const [historyError, setHistoryError] = useState("");
  const [busy, setBusy] = useState(false);

  function navigateTo(page) {
    if (window.location.hash !== `#${page}`) {
      window.history.pushState(null, "", `#${page}`);
    }
    setActivePage(page);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  useEffect(() => {
    async function checkHealth() {
      setHealth({ state: "loading" });
      try {
        const response = await fetch(`${apiBaseUrl}/health`);
        const result = await response.json();
        if (!response.ok) {
          throw new Error(result.detail || "The service could not be reached.");
        }
        setHealth({ state: "connected" });
      } catch (healthError) {
        setHealth({
          state: "error",
          message:
            healthError instanceof Error
              ? healthError.message
              : "The service could not be reached.",
        });
      }
    }

    checkHealth();
  }, []);

  useEffect(() => {
    function syncPageFromHash() {
      setActivePage(getPageFromHash());
    }
    window.addEventListener("hashchange", syncPageFromHash);
    window.addEventListener("popstate", syncPageFromHash);
    return () => {
      window.removeEventListener("hashchange", syncPageFromHash);
      window.removeEventListener("popstate", syncPageFromHash);
    };
  }, []);

  useEffect(() => {
    if (activePage !== "history") {
      return undefined;
    }

    let cancelled = false;
    async function loadHistory() {
      setHistoryBusy(true);
      setHistoryError("");
      try {
        const skip = (historyPage - 1) * historyPageSize;
        const response = await fetch(
          `${apiBaseUrl}/documents?limit=${historyPageSize}&skip=${skip}`,
        );
        const result = await response.json();
        if (!response.ok) {
          throw new Error(result.detail || "Upload history could not be loaded.");
        }
        if (!cancelled) {
          setHistory(result.documents);
          setHistoryTotal(result.total);
        }
      } catch (requestError) {
        if (!cancelled) {
          setHistoryError(
            requestError instanceof Error
              ? requestError.message
              : "Upload history could not be loaded.",
          );
        }
      } finally {
        if (!cancelled) {
          setHistoryBusy(false);
        }
      }
    }

    loadHistory();
    return () => {
      cancelled = true;
    };
  }, [activePage, historyPage]);

  async function loadQuestions(selectedLesson) {
    const response = await fetch(
      `${apiBaseUrl}/questions?lesson=${encodeURIComponent(selectedLesson)}`,
    );
    const result = await response.json();
    if (!response.ok) {
      throw new Error(result.detail || "The question bank could not be loaded.");
    }
    setQuestions(result.questions);
  }

  async function handleUpload(event) {
    event.preventDefault();
    setUploadError("");
    setUploadMessage("");

    if (!file) {
      setUploadError("Choose a PDF to upload.");
      return;
    }

    const formData = new FormData();
    formData.append("file", file);
    formData.append("lesson", lesson);
    formData.append("source_type", sourceType);
    formData.append("language", language);

    setBusy(true);
    try {
      const response = await fetch(`${apiBaseUrl}/documents`, {
        method: "POST",
        body: formData,
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.detail || "The PDF could not be processed.");
      }

      setUploadMessage(
        `${result.source_name} was added to upload history with ${result.question_count} extracted questions.`,
      );
      setFile(null);
      event.target.reset();
    } catch (requestError) {
      setUploadError(
        requestError instanceof Error
          ? requestError.message
          : "The PDF could not be processed.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function handleLoadLesson(event) {
    event.preventDefault();
    setBankError("");
    setQuestions([]);
    setBusy(true);
    try {
      await loadQuestions(lesson);
    } catch (requestError) {
      setBankError(
        requestError instanceof Error
          ? requestError.message
          : "The question bank could not be loaded.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function handleGeneratePaper(event) {
    event.preventDefault();
    setPaperError("");
    setPaperMessage("");
    setBusy(true);

    try {
      const response = await fetch(`${apiBaseUrl}/question-papers`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          lesson,
          title: paperTitle,
          question_count: Number(paperQuestionCount),
          marks_per_question: Number(paperMarks),
          duration_minutes: Number(paperDuration),
        }),
      });

      if (!response.ok) {
        const result = await response.json();
        throw new Error(
          result.detail || "The question paper could not be created.",
        );
      }

      const pdf = await response.blob();
      const downloadUrl = URL.createObjectURL(pdf);
      const link = document.createElement("a");
      link.href = downloadUrl;
      link.download = `${paperTitle.trim().replace(/[^a-z0-9-_]+/gi, "-") || "question-paper"}.pdf`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(downloadUrl), 1000);
      setPaperMessage("Your question paper has been downloaded.");
    } catch (generationError) {
      setPaperError(
        generationError instanceof Error
          ? generationError.message
          : "The question paper could not be created.",
      );
    } finally {
      setBusy(false);
    }
  }

  const visibleQuestions = questions.filter(
    (question) =>
      sourceFilter === "all" || question.source_type === sourceFilter,
  );
  const groupedQuestions = visibleQuestions.reduce((groups, question) => {
    const key = question.source_id;
    if (!groups[key]) {
      groups[key] = {
        sourceId: question.source_id,
        sourceType: question.source_type,
        name: question.source_name,
        items: [],
      };
    }
    groups[key].items.push(question);
    return groups;
  }, {});
  const textbookCount = questions.filter(
    (question) => question.source_type === "textbook",
  ).length;
  const guideCount = questions.filter(
    (question) => question.source_type === "guide",
  ).length;
  const historyPageCount = Math.max(
    1,
    Math.ceil(historyTotal / historyPageSize),
  );
  const pageHeading = {
    upload: {
      title: "Add source document",
      description: "Upload a textbook or guide PDF to extract its lesson questions.",
    },
    bank: {
      title: "Question bank",
      description: "Browse saved questions by lesson and source document.",
    },
    paper: {
      title: "Create question paper",
      description: "Automatically select questions from a lesson bank and download a printable PDF.",
    },
    history: {
      title: "Upload history",
      description: "Review and download the original PDFs you have uploaded.",
    },
  }[activePage];

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <aside className="fixed inset-y-0 left-0 z-20 hidden w-64 flex-col border-r border-slate-200 bg-white px-5 py-6 lg:flex">
        <button
          className="flex items-center gap-3 rounded-lg text-left focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand"
          onClick={() => navigateTo("upload")}
          type="button"
        >
          <span className="flex h-11 w-11 items-center justify-center rounded-lg bg-brand text-base font-semibold text-white">
            VV
          </span>
          <span>
            <span className="block text-sm font-semibold leading-5 text-slate-900">
              Vidya Vikas
            </span>
            <span className="block text-xs text-slate-500">Learning workspace</span>
          </span>
        </button>

        <nav aria-label="Main navigation" className="mt-10">
          <p className="mb-3 px-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-400">
            Workspace
          </p>
          <div className="space-y-1">
            {pageItems.map((item, index) => (
              <button
                aria-current={activePage === item.id ? "page" : undefined}
                className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-sm font-medium transition-colors ${
                  activePage === item.id
                    ? "bg-blue-50 font-semibold text-brand"
                    : "text-slate-600 hover:bg-slate-50 hover:text-slate-900"
                }`}
                key={item.id}
                onClick={() => navigateTo(item.id)}
                type="button"
              >
                <span className="w-5 text-xs text-slate-400">
                  {String(index + 1).padStart(2, "0")}
                </span>
                {item.label}
              </button>
            ))}
          </div>
        </nav>

        <div className="mt-auto rounded-xl border border-slate-200 bg-slate-50 p-4">
          <p className="text-sm font-semibold text-slate-800">Keep sources together</p>
          <p className="mt-1.5 text-xs leading-5 text-slate-500">
            Use the same lesson name to combine questions from a textbook and a
            guide.
          </p>
        </div>
      </aside>

      <div className="lg:pl-64">
        <header className="sticky top-0 z-10 flex h-16 items-center justify-between border-b border-slate-200 bg-white/95 px-4 backdrop-blur sm:px-6 lg:px-8">
          <div className="flex items-center gap-3 lg:hidden">
            <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand text-sm font-semibold text-white">
              VV
            </span>
            <span className="text-sm font-semibold">Vidya Vikas</span>
          </div>
          <p className="hidden text-sm text-slate-500 lg:block">
            Learning workspace <span className="mx-2 text-slate-300">/</span>
            <span className="font-medium text-slate-700">{pageHeading.title}</span>
          </p>
          <div className="ml-auto flex items-center gap-3">
            <span
              className={`inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-medium ${
                health.state === "connected"
                  ? "border-green-200 bg-green-50 text-green-700"
                  : health.state === "error"
                    ? "border-red-200 bg-red-50 text-red-700"
                    : "border-slate-200 bg-slate-50 text-slate-600"
              }`}
              title={health.state === "error" ? health.message : undefined}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  health.state === "connected"
                    ? "bg-green-600"
                    : health.state === "error"
                      ? "bg-red-600"
                      : "bg-slate-400"
                }`}
              />
              {health.state === "connected"
                ? "Database connected"
                : health.state === "error"
                  ? "Database unavailable"
                  : "Checking database"}
            </span>
          </div>
        </header>

        <nav
          aria-label="Main navigation"
          className="flex gap-2 overflow-x-auto border-b border-slate-200 bg-white px-4 py-2 lg:hidden"
        >
          {pageItems.map((item) => (
            <button
              aria-current={activePage === item.id ? "page" : undefined}
              className={`shrink-0 rounded-lg px-3 py-2 text-xs font-medium ${
                activePage === item.id
                  ? "bg-blue-50 text-brand"
                  : "text-slate-500 hover:bg-slate-50"
              }`}
              key={item.id}
              onClick={() => navigateTo(item.id)}
              type="button"
            >
              {item.label}
            </button>
          ))}
        </nav>

        <main className="mx-auto max-w-[1440px] px-4 py-8 sm:px-6 sm:py-10 lg:px-8">
          <section className="mb-8">
            <p className="text-xs font-semibold uppercase tracking-[0.14em] text-brand">
              Study tools
            </p>
            <h1 className="mt-2 text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl">
              {pageHeading.title}
            </h1>
            <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-600 sm:text-base">
              {pageHeading.description}
            </p>
          </section>

          {activePage === "upload" && (
            <section className="max-w-3xl rounded-2xl border border-slate-200 bg-white p-5 sm:p-6">
              <form className="space-y-5" onSubmit={handleUpload}>
                <label className="block text-sm font-medium text-slate-700">
                  Lesson name <span className="text-red-600">*</span>
                  <input
                    className="mt-1.5 h-11 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm font-normal text-slate-900 outline-none transition placeholder:text-slate-400 hover:border-slate-400 focus:border-brand focus:ring-2 focus:ring-brand/15"
                    maxLength={120}
                    onChange={(event) => setLesson(event.target.value)}
                    placeholder="e.g. Quadratic Equations"
                    required
                    value={lesson}
                  />
                </label>

                <div className="grid gap-4 sm:grid-cols-2">
                  <label className="block text-sm font-medium text-slate-700">
                    Source type <span className="text-red-600">*</span>
                    <select
                      className="mt-1.5 h-11 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm font-normal text-slate-900 outline-none transition hover:border-slate-400 focus:border-brand focus:ring-2 focus:ring-brand/15"
                      onChange={(event) => setSourceType(event.target.value)}
                      value={sourceType}
                    >
                      <option value="textbook">Textbook</option>
                      <option value="guide">Guide</option>
                    </select>
                  </label>
                  <label className="block text-sm font-medium text-slate-700">
                    OCR language
                    <select
                      className="mt-1.5 h-11 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm font-normal text-slate-900 outline-none transition hover:border-slate-400 focus:border-brand focus:ring-2 focus:ring-brand/15"
                      onChange={(event) => setLanguage(event.target.value)}
                      value={language}
                    >
                      <option value="eng">English</option>
                      <option value="hin">Hindi</option>
                      <option value="mar">Marathi</option>
                    </select>
                  </label>
                </div>

                <label className="block text-sm font-medium text-slate-700">
                  PDF document <span className="text-red-600">*</span>
                  <input
                    accept="application/pdf,.pdf"
                    className="mt-1.5 block min-h-11 w-full rounded-lg border border-slate-300 bg-white text-sm font-normal text-slate-600 outline-none transition file:mr-3 file:h-10 file:border-0 file:border-r file:border-slate-300 file:bg-slate-50 file:px-3 file:text-sm file:font-medium file:text-slate-700 hover:border-slate-400 focus:border-brand focus:ring-2 focus:ring-brand/15"
                    onChange={(event) =>
                      setFile(event.target.files?.[0] || null)
                    }
                    required
                    type="file"
                  />
                  <span className="mt-1.5 block text-xs text-slate-500">
                    PDF only · up to 20 MB
                  </span>
                </label>

                <p className="rounded-lg border border-blue-100 bg-blue-50 px-3 py-2.5 text-xs leading-5 text-slate-600">
                  Only upload documents you own or are authorized to process.
                  Original PDFs are retained and can be downloaded from Upload
                  history.
                </p>

                {uploadError && (
                  <p
                    aria-live="assertive"
                    className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
                    role="alert"
                  >
                    {uploadError}
                  </p>
                )}
                {uploadMessage && (
                  <p
                    aria-live="polite"
                    className="rounded-lg border border-green-200 bg-green-50 px-3 py-2 text-sm text-green-700"
                    role="status"
                  >
                    {uploadMessage}
                  </p>
                )}

                <button
                  className="inline-flex h-11 w-full items-center justify-center rounded-lg bg-brand px-4 text-sm font-semibold text-white transition-colors duration-200 hover:bg-brand-dark focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand disabled:cursor-wait disabled:opacity-60 sm:w-auto"
                  disabled={busy}
                  type="submit"
                >
                  {busy ? "Processing PDF…" : "Upload and extract questions"}
                </button>
              </form>
            </section>
          )}

          {activePage === "bank" && (
            <div className="grid gap-6">
              <section className="min-w-0 rounded-2xl border border-slate-200 bg-white p-5 sm:p-6">
                <form
                  className="mb-5 flex flex-col gap-3 border-b border-slate-100 pb-5 sm:flex-row sm:items-end"
                  onSubmit={handleLoadLesson}
                >
                  <label className="block flex-1 text-sm font-medium text-slate-700">
                    Lesson name
                    <input
                      className="mt-1.5 h-11 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm font-normal text-slate-900 outline-none transition placeholder:text-slate-400 hover:border-slate-400 focus:border-brand focus:ring-2 focus:ring-brand/15"
                      onChange={(event) => setLesson(event.target.value)}
                      placeholder="Enter the lesson used during upload"
                      required
                      value={lesson}
                    />
                  </label>
                  <button
                    className="inline-flex h-11 items-center justify-center rounded-lg border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-700 transition-colors hover:bg-slate-50 disabled:opacity-60"
                    disabled={busy}
                    type="submit"
                  >
                    Load lesson
                  </button>
                </form>

                <div className="flex flex-col justify-between gap-4 border-b border-slate-100 pb-5 sm:flex-row sm:items-start">
                  <div>
                    <div className="flex items-center gap-2">
                      <h2 className="text-lg font-semibold text-slate-900">
                        Saved questions
                      </h2>
                      <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-600">
                        {questions.length}
                      </span>
                    </div>
                    <p className="mt-1 text-sm text-slate-500">
                      {lesson
                        ? `Lesson: ${lesson}`
                        : "Load a lesson to browse its saved questions."}
                    </p>
                  </div>
                  <div
                    aria-label="Filter question sources"
                    className="inline-flex w-fit rounded-lg bg-slate-100 p-1"
                    role="group"
                  >
                    {[
                      { id: "all", label: "All" },
                      { id: "textbook", label: "Textbook" },
                      { id: "guide", label: "Guide" },
                    ].map((filter) => (
                      <button
                        aria-pressed={sourceFilter === filter.id}
                        className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                          sourceFilter === filter.id
                            ? "bg-white text-brand"
                            : "text-slate-500 hover:text-slate-800"
                        }`}
                        key={filter.id}
                        onClick={() => setSourceFilter(filter.id)}
                        type="button"
                      >
                        {filter.label}
                      </button>
                    ))}
                  </div>
                </div>

                {bankError && (
                  <p
                    className="mt-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
                    role="alert"
                  >
                    {bankError}
                  </p>
                )}

                {questions.length > 0 && (
                  <div className="grid grid-cols-2 gap-3 py-4">
                    <div className="rounded-lg border border-slate-200 px-3 py-2.5">
                      <p className="text-xs text-slate-500">Textbook questions</p>
                      <p className="mt-0.5 text-lg font-semibold text-slate-900">
                        {textbookCount}
                      </p>
                    </div>
                    <div className="rounded-lg border border-slate-200 px-3 py-2.5">
                      <p className="text-xs text-slate-500">Guide questions</p>
                      <p className="mt-0.5 text-lg font-semibold text-slate-900">
                        {guideCount}
                      </p>
                    </div>
                  </div>
                )}

                <div className="space-y-4 pt-4">
                  {Object.values(groupedQuestions).map((group) => (
                    <article
                      className="overflow-hidden rounded-xl border border-slate-200"
                      key={group.sourceId}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2 bg-slate-50 px-4 py-3">
                        <div className="flex min-w-0 items-center gap-2">
                          <span
                            className={`inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-md ${
                              group.sourceType === "textbook"
                                ? "bg-blue-100 text-brand"
                                : "bg-violet-100 text-violet-700"
                            }`}
                          >
                            {group.sourceType === "textbook" ? "T" : "G"}
                          </span>
                          <div className="min-w-0">
                            <h3 className="truncate text-sm font-semibold text-slate-800">
                              {group.name}
                            </h3>
                            <p className="text-xs capitalize text-slate-500">
                              {group.sourceType}
                            </p>
                          </div>
                        </div>
                        <span className="rounded-full border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-600">
                          {group.items.length}{" "}
                          {group.items.length === 1 ? "question" : "questions"}
                        </span>
                      </div>
                      <ol className="divide-y divide-slate-100">
                        {group.items.map((question, index) => (
                          <li
                            className="grid gap-2 px-4 py-3.5 sm:grid-cols-[5.5rem_1fr]"
                            key={`${group.name}-${question.page}-${index}`}
                          >
                            <span className="pt-0.5 text-xs font-medium text-slate-500">
                              Page {question.page}
                            </span>
                            <p className="whitespace-pre-wrap text-sm leading-6 text-slate-800">
                              {question.text}
                            </p>
                          </li>
                        ))}
                      </ol>
                    </article>
                  ))}

                  {questions.length === 0 && (
                    <div className="flex min-h-64 flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-slate-50 px-6 py-10 text-center">
                      <h3 className="text-sm font-semibold text-slate-800">
                        Your lesson bank is ready to build
                      </h3>
                      <p className="mt-1 max-w-sm text-sm leading-6 text-slate-500">
                        Enter a lesson name to view its saved questions. Upload
                        a textbook or guide if the bank is empty.
                      </p>
                    </div>
                  )}
                  {questions.length > 0 && visibleQuestions.length === 0 && (
                    <p className="rounded-lg bg-slate-50 px-4 py-6 text-center text-sm text-slate-500">
                      No {sourceFilter} questions in this lesson.
                    </p>
                  )}
                </div>
              </section>

            </div>
          )}

          {activePage === "paper" && (
            <div className="grid gap-6 xl:grid-cols-12">
              <section className="rounded-2xl border border-slate-200 bg-white p-5 sm:p-6 xl:col-span-5">
                <h2 className="text-base font-semibold text-slate-900">
                  Choose a lesson
                </h2>
                <p className="mt-1 text-sm leading-5 text-slate-500">
                  Papers use questions from the textbook and guide sources saved
                  for this lesson.
                </p>
                <form
                  className="mt-5 space-y-4"
                  onSubmit={handleLoadLesson}
                >
                  <label className="block text-sm font-medium text-slate-700">
                    Lesson name
                    <input
                      className="mt-1.5 h-11 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm font-normal text-slate-900 outline-none transition focus:border-brand focus:ring-2 focus:ring-brand/15"
                      onChange={(event) => setLesson(event.target.value)}
                      placeholder="Enter the lesson used during upload"
                      required
                      value={lesson}
                    />
                  </label>
                  {bankError && (
                    <p
                      className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
                      role="alert"
                    >
                      {bankError}
                    </p>
                  )}
                  <button
                    className="inline-flex h-11 w-full items-center justify-center rounded-lg border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-700 transition-colors hover:bg-slate-50 disabled:opacity-60"
                    disabled={busy || !lesson.trim()}
                    type="submit"
                  >
                    {busy ? "Loading questions…" : "Load lesson questions"}
                  </button>
                </form>
                <div className="mt-5 grid grid-cols-2 gap-3 border-t border-slate-100 pt-4">
                  <div className="rounded-lg border border-slate-200 px-3 py-2.5">
                    <p className="text-xs text-slate-500">Available questions</p>
                    <p className="mt-0.5 text-lg font-semibold text-slate-900">
                      {questions.length}
                    </p>
                  </div>
                  <div className="rounded-lg border border-slate-200 px-3 py-2.5">
                    <p className="text-xs text-slate-500">Available marks</p>
                    <p className="mt-0.5 text-lg font-semibold text-slate-900">
                      {questions.length * Number(paperMarks || 0)}
                    </p>
                  </div>
                </div>
              </section>

              <section className="h-fit rounded-2xl border border-slate-200 bg-white p-5 sm:p-6 xl:col-span-7">
                <h2 className="text-base font-semibold text-slate-900">
                  Paper settings
                </h2>
                <p className="mt-1 text-sm leading-5 text-slate-500">
                  Questions are selected randomly without repeats.
                </p>
                <form className="mt-5 space-y-4" onSubmit={handleGeneratePaper}>
                  <label className="block text-sm font-medium text-slate-700">
                    Paper title
                    <input
                      className="mt-1.5 h-11 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm font-normal text-slate-900 outline-none transition focus:border-brand focus:ring-2 focus:ring-brand/15"
                      maxLength={100}
                      onChange={(event) => setPaperTitle(event.target.value)}
                      required
                      value={paperTitle}
                    />
                  </label>
                  <div className="grid grid-cols-3 gap-3">
                    <label className="block text-sm font-medium text-slate-700">
                      Questions
                      <input
                        className="mt-1.5 h-11 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm font-normal text-slate-900 outline-none focus:border-brand focus:ring-2 focus:ring-brand/15"
                        max="100"
                        min="1"
                        onChange={(event) =>
                          setPaperQuestionCount(event.target.value)
                        }
                        required
                        type="number"
                        value={paperQuestionCount}
                      />
                    </label>
                    <label className="block text-sm font-medium text-slate-700">
                      Marks each
                      <input
                        className="mt-1.5 h-11 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm font-normal text-slate-900 outline-none focus:border-brand focus:ring-2 focus:ring-brand/15"
                        max="100"
                        min="1"
                        onChange={(event) => setPaperMarks(event.target.value)}
                        required
                        type="number"
                        value={paperMarks}
                      />
                    </label>
                    <label className="block text-sm font-medium text-slate-700">
                      Minutes
                      <input
                        className="mt-1.5 h-11 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm font-normal text-slate-900 outline-none focus:border-brand focus:ring-2 focus:ring-brand/15"
                        max="600"
                        min="1"
                        onChange={(event) =>
                          setPaperDuration(event.target.value)
                        }
                        required
                        type="number"
                        value={paperDuration}
                      />
                    </label>
                  </div>
                  <p className="text-xs text-slate-500">
                    Total marks:{" "}
                    {Number(paperQuestionCount || 0) * Number(paperMarks || 0)}
                  </p>
                  {paperError && (
                    <p
                      className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
                      role="alert"
                    >
                      {paperError}
                    </p>
                  )}
                  {paperMessage && (
                    <p
                      className="rounded-lg border border-green-200 bg-green-50 px-3 py-2 text-sm text-green-700"
                      role="status"
                    >
                      {paperMessage}
                    </p>
                  )}
                  <button
                    className="inline-flex h-11 w-full items-center justify-center rounded-lg bg-brand px-4 text-sm font-semibold text-white transition-colors duration-200 hover:bg-brand-dark focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand disabled:cursor-not-allowed disabled:opacity-50"
                    disabled={busy || !lesson.trim()}
                    type="submit"
                  >
                    {busy ? "Creating paper…" : "Create and download PDF"}
                  </button>
                </form>
              </section>
            </div>
          )}

          {activePage === "history" && (
            <section className="rounded-2xl border border-slate-200 bg-white p-5 sm:p-6">
              <div className="flex flex-col justify-between gap-3 border-b border-slate-100 pb-5 sm:flex-row sm:items-center">
                <div>
                  <h2 className="text-lg font-semibold text-slate-900">
                    Uploaded source PDFs
                  </h2>
                  <p className="mt-1 text-sm text-slate-500">
                    {historyTotal} {historyTotal === 1 ? "document" : "documents"}{" "}
                    stored
                  </p>
                </div>
                <p className="text-xs text-slate-500">
                  Originals are retained in MongoDB GridFS.
                </p>
              </div>

              {historyError && (
                <p
                  className="mt-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
                  role="alert"
                >
                  {historyError}
                </p>
              )}

              {historyBusy ? (
                <p className="py-12 text-center text-sm text-slate-500">
                  Loading upload history…
                </p>
              ) : history.length > 0 ? (
                <div className="divide-y divide-slate-100">
                  {history.map((document) => (
                    <article
                      className="flex flex-col gap-4 py-5 sm:flex-row sm:items-center sm:justify-between"
                      key={document.source_id}
                    >
                      <div className="flex min-w-0 items-start gap-3">
                        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-blue-50 text-xs font-semibold text-brand">
                          PDF
                        </span>
                        <div className="min-w-0">
                          <h3 className="truncate text-sm font-semibold text-slate-800">
                            {document.source_name}
                          </h3>
                          <p className="mt-1 text-xs text-slate-500">
                            {document.lesson} ·{" "}
                            <span className="capitalize">
                              {document.source_type}
                            </span>
                          </p>
                          <p className="mt-1 text-xs text-slate-500">
                            {new Date(document.uploaded_at).toLocaleString()} ·{" "}
                            {document.question_count} extracted questions
                          </p>
                        </div>
                      </div>
                      <a
                        className="inline-flex h-10 shrink-0 items-center justify-center rounded-lg border border-slate-300 px-4 text-sm font-medium text-slate-700 transition-colors hover:bg-slate-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
                        href={`${apiBaseUrl}/documents/${encodeURIComponent(document.source_id)}/file`}
                      >
                        Download original
                      </a>
                    </article>
                  ))}
                </div>
              ) : !historyError ? (
                <div className="py-14 text-center">
                  <h3 className="text-sm font-semibold text-slate-800">
                    No uploaded PDFs yet
                  </h3>
                  <p className="mt-1 text-sm text-slate-500">
                    Uploaded textbooks and guides will appear here.
                  </p>
                  <button
                    className="mt-4 rounded-lg bg-brand px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-dark"
                    onClick={() => navigateTo("upload")}
                    type="button"
                  >
                    Add a source document
                  </button>
                </div>
              ) : null}

              {historyTotal > historyPageSize && (
                <div className="flex items-center justify-between border-t border-slate-100 pt-4">
                  <p className="text-xs text-slate-500">
                    Page {historyPage} of {historyPageCount}
                  </p>
                  <div className="flex gap-2">
                    <button
                      className="rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-700 disabled:opacity-40"
                      disabled={historyBusy || historyPage <= 1}
                      onClick={() =>
                        setHistoryPage((current) => Math.max(1, current - 1))
                      }
                      type="button"
                    >
                      Previous
                    </button>
                    <button
                      className="rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-700 disabled:opacity-40"
                      disabled={historyBusy || historyPage >= historyPageCount}
                      onClick={() =>
                        setHistoryPage((current) =>
                          Math.min(historyPageCount, current + 1),
                        )
                      }
                      type="button"
                    >
                      Next
                    </button>
                  </div>
                </div>
              )}
            </section>
          )}

          <footer className="mt-8 border-t border-slate-200 pt-5 text-xs leading-5 text-slate-500">
            Upload only documents you are authorized to process. OCR results
            should be reviewed against the cited source page.
          </footer>
        </main>
      </div>
    </div>
  );
}

export default App;
