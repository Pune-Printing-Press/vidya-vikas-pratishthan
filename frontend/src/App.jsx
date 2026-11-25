import { useEffect, useState } from "react";

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL || "/api";

function App() {
  const [health, setHealth] = useState({ state: "loading" });

  async function checkHealth() {
    setHealth({ state: "loading" });

    try {
      const response = await fetch(`${apiBaseUrl}/health`);
      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.detail || "The service could not be reached.");
      }

      setHealth({ state: "connected", database: result.database });
    } catch (error) {
      setHealth({
        state: "error",
        message: error instanceof Error ? error.message : "The service could not be reached.",
      });
    }
  }

  useEffect(() => {
    checkHealth();
  }, []);

  const isConnected = health.state === "connected";

  return (
    <main className="min-h-screen bg-slate-50 px-6 py-16 text-slate-900">
      <div className="mx-auto flex max-w-3xl flex-col gap-10">
        <header className="space-y-4">
          <p className="text-sm font-semibold uppercase tracking-[0.2em] text-indigo-600">
            Full-stack starter
          </p>
          <h1 className="text-4xl font-bold tracking-tight sm:text-5xl">
            Vidya Vikas Pratishthan
          </h1>
          <p className="max-w-2xl text-lg leading-8 text-slate-600">
            Your React and FastAPI application is ready. This starter connects
            the frontend to an API backed by MongoDB.
          </p>
        </header>

        <section
          aria-live="polite"
          className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8"
        >
          <div className="flex flex-col gap-5 sm:flex-row sm:items-start sm:justify-between">
            <div className="space-y-2">
              <h2 className="text-xl font-semibold">Service status</h2>
              <p className="text-slate-600">
                {health.state === "loading" && "Checking the API and database…"}
                {isConnected && "The API and MongoDB are connected."}
                {health.state === "error" && health.message}
              </p>
              {isConnected && (
                <p className="text-sm text-slate-500">
                  Database: {health.database}
                </p>
              )}
            </div>
            <span
              className={`inline-flex w-fit items-center rounded-full px-3 py-1 text-sm font-medium ${
                isConnected
                  ? "bg-emerald-50 text-emerald-700"
                  : health.state === "error"
                    ? "bg-rose-50 text-rose-700"
                    : "bg-slate-100 text-slate-600"
              }`}
            >
              {isConnected
                ? "Connected"
                : health.state === "error"
                  ? "Unavailable"
                  : "Checking"}
            </span>
          </div>
          <button
            className="mt-6 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-2 disabled:cursor-wait disabled:opacity-60"
            disabled={health.state === "loading"}
            onClick={checkHealth}
            type="button"
          >
            Check again
          </button>
        </section>

        <footer className="text-sm text-slate-500">
          Built with React, Tailwind CSS, FastAPI, and MongoDB.
        </footer>
      </div>
    </main>
  );
}

export default App;
