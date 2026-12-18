import { useEffect, useState } from "react";
import { api } from "./lib/api.js";
import BankPage from "./pages/BankPage.jsx";
import CheckPage from "./pages/CheckPage.jsx";
import PaperPage from "./pages/PaperPage.jsx";
import PapersPage from "./pages/PapersPage.jsx";
import UploadPage from "./pages/UploadPage.jsx";

const pages = [
  {
    id: "upload",
    label: "Upload PDFs",
    title: "Upload textbooks and guides",
    description: "Add English and Marathi textbooks, guides and model question papers for SSC and CBSE.",
    component: UploadPage,
  },
  {
    id: "bank",
    label: "Question bank",
    title: "Question bank",
    description: "Lesson-wise questions from every upload. Download any bank as a PDF.",
    component: BankPage,
  },
  {
    id: "check",
    label: "Medium check",
    title: "English and Marathi medium check",
    description: "Compares the English and Marathi editions of every textbook and guide, lesson by lesson.",
    component: CheckPage,
  },
  {
    id: "paper",
    label: "Create question paper",
    title: "Create question paper",
    description: "Choose the board, subject, medium and paper type (marks and time follow from it), then the lessons and the share of easy, medium and difficult marks.",
    component: PaperPage,
  },
  {
    id: "papers",
    label: "Saved papers",
    title: "Saved question papers",
    description: "Open, translate or download papers you created earlier.",
    component: PapersPage,
  },
];

function parseHash() {
  const [id, ...rest] = window.location.hash.slice(1).split("/");
  const page = pages.find((item) => item.id === id) || pages[0];
  return { page: page.id, param: rest.join("/") || null };
}

function useHealth() {
  const [health, setHealth] = useState({ state: "loading" });
  useEffect(() => {
    api("/health")
      .then(() => setHealth({ state: "ok" }))
      .catch((error) => setHealth({ state: "error", message: error.message }));
  }, []);
  return health;
}

function HealthBadge({ health }) {
  const styles = {
    ok: ["border-green-200 bg-green-50 text-green-700", "bg-green-600", "Connected"],
    error: ["border-red-200 bg-red-50 text-red-700", "bg-red-600", "Server unavailable"],
    loading: ["border-slate-200 bg-slate-50 text-slate-600", "bg-slate-400", "Checking server"],
  }[health.state];
  return (
    <span
      className={`inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-medium ${styles[0]}`}
      title={health.message}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${styles[1]}`} />
      {styles[2]}
    </span>
  );
}

export default function App() {
  const [route, setRoute] = useState(parseHash);
  const [routeState, setRouteState] = useState(null);
  const health = useHealth();

  useEffect(() => {
    const onHashChange = () => {
      setRoute(parseHash());
      setRouteState(null);
    };
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  function navigate(path, state = null) {
    window.history.pushState(null, "", `#${path}`);
    setRoute(parseHash());
    setRouteState(state);
    window.scrollTo({ top: 0 });
  }

  const page = pages.find((item) => item.id === route.page);
  const Page = page.component;
  const navButton = (item, mobile) => {
    const active = route.page === item.id;
    return (
      <button
        aria-current={active ? "page" : undefined}
        className={
          mobile
            ? `shrink-0 rounded-lg px-3 py-2 text-xs font-medium ${active ? "bg-blue-50 text-brand" : "text-slate-500 hover:bg-slate-50"}`
            : `flex w-full items-center rounded-lg px-3 py-2.5 text-left text-sm font-medium transition-colors ${
                active ? "bg-blue-50 font-semibold text-brand" : "text-slate-600 hover:bg-slate-50 hover:text-slate-900"
              }`
        }
        key={item.id}
        onClick={() => navigate(item.id)}
        type="button"
      >
        {item.label}
      </button>
    );
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 print:bg-white">
      <aside className="fixed inset-y-0 left-0 z-20 hidden w-64 flex-col border-r border-slate-200 bg-white px-5 py-6 lg:flex print:hidden">
        <div className="flex items-center gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-lg bg-brand text-base font-semibold text-white">
            VV
          </span>
          <span>
            <span className="block text-sm font-semibold leading-5 text-slate-900">Vidya Vikas</span>
            <span className="block text-xs text-slate-500">Question bank & papers</span>
          </span>
        </div>
        <nav aria-label="Main navigation" className="mt-10 space-y-1">
          {pages.map((item) => navButton(item, false))}
        </nav>
        <div className="mt-auto rounded-xl border border-slate-200 bg-slate-50 p-4">
          <p className="text-sm font-semibold text-slate-800">Tip</p>
          <p className="mt-1.5 text-xs leading-5 text-slate-500">
            Upload a guide that has a model question paper: new papers will follow its layout and marks.
          </p>
        </div>
      </aside>

      <div className="lg:pl-64 print:pl-0">
        <header className="sticky top-0 z-10 flex h-16 items-center justify-between border-b border-slate-200 bg-white/95 px-4 backdrop-blur sm:px-6 lg:px-8 print:hidden">
          <div className="flex items-center gap-3 lg:hidden">
            <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand text-sm font-semibold text-white">
              VV
            </span>
            <span className="text-sm font-semibold">Vidya Vikas</span>
          </div>
          <p className="hidden text-sm text-slate-500 lg:block">
            Vidya Vikas Pratishthan <span className="mx-2 text-slate-300">/</span>
            <span className="font-medium text-slate-700">{page.title}</span>
          </p>
          <div className="ml-auto">
            <HealthBadge health={health} />
          </div>
        </header>

        <nav aria-label="Main navigation" className="flex gap-2 overflow-x-auto border-b border-slate-200 bg-white px-4 py-2 lg:hidden print:hidden">
          {pages.map((item) => navButton(item, true))}
        </nav>

        <main className="mx-auto max-w-[1280px] px-4 py-8 sm:px-6 sm:py-10 lg:px-8 print:max-w-none print:p-0">
          <section className="mb-8 print:hidden">
            <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">{page.title}</h1>
            <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-600">{page.description}</p>
          </section>
          <Page key={`${route.page}/${route.param}`} navigate={navigate} param={route.param} state={routeState} />
        </main>
      </div>
    </div>
  );
}
