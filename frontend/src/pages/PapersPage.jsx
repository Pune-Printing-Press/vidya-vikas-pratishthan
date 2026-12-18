import { Alert, Button, Card, EmptyState } from "../components/ui.jsx";
import { api } from "../lib/api.js";
import { LANGUAGES, gradeLabel, label } from "../lib/constants.js";
import { useLoad } from "../lib/hooks.js";

export default function PapersPage({ navigate }) {
  const { data, error, reload } = useLoad(() => api("/papers"), []);

  async function remove(paper) {
    if (!window.confirm(`Delete "${paper.title}"?`)) return;
    try {
      await api(`/papers/${paper.paper_id}`, { method: "DELETE" });
      reload();
    } catch (requestError) {
      window.alert(requestError.message);
    }
  }

  return (
    <Card
      actions={<Button onClick={() => navigate("paper")}>Create paper</Button>}
      title="Saved question papers"
    >
      <Alert>{error}</Alert>
      {data?.papers.length === 0 && <EmptyState title="No question papers yet" />}
      <ul className="divide-y divide-slate-100">
        {data?.papers.map((paper) => (
          <li className="flex flex-wrap items-center gap-3 py-3" key={paper.paper_id}>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-semibold text-slate-800">{paper.title}</p>
              <p className="text-xs text-slate-500">
                {paper.board} · {gradeLabel(paper.grade)} · {paper.subject} · {label(LANGUAGES, paper.language)}
                {paper.has_marathi && paper.language !== "mr" && " + Marathi"} · {paper.total_marks} marks ·{" "}
                {paper.counts.easy}/{paper.counts.medium}/{paper.counts.hard} easy/medium/difficult ·{" "}
                {new Date(paper.created_at).toLocaleDateString()}
              </p>
            </div>
            <Button onClick={() => navigate(`paper/${paper.paper_id}`)} variant="ghost">
              Open
            </Button>
            <Button onClick={() => remove(paper)} variant="danger">
              Delete
            </Button>
          </li>
        ))}
      </ul>
    </Card>
  );
}
