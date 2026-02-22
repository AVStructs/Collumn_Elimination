import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { listProblems, deleteProblem, type ProblemStatus } from "../api/client";

function statusBadge(status: string) {
  const map: Record<string, string> = {
    pending: "bg-stone-600 text-stone-300",
    running: "bg-amber-600/30 text-amber-400",
    solved: "bg-emerald-600/30 text-emerald-400",
    failed: "bg-red-600/30 text-red-400",
  };
  return (
    <span
      className={`rounded px-2 py-0.5 text-xs font-medium ${map[status] ?? "bg-stone-600"}`}
    >
      {status}
    </span>
  );
}

function ProblemCard({
  p,
  onDelete,
}: {
  p: ProblemStatus;
  onDelete: (id: string) => void;
}) {
  const created = new Date(p.created_at).toLocaleString();
  const isSolved = p.status === "solved";
  return (
    <div className="rounded-lg border border-stone-700 bg-stone-900/50 p-4">
      <div className="flex items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="font-medium text-stone-200">
              {p.name || p.id.slice(0, 8)}
            </span>
            {statusBadge(p.status)}
          </div>
          <p className="mt-1 text-sm text-stone-500">
            K={p.num_vehicles} · Q={p.vehicle_capacity} · {created}
          </p>
        </div>
        <div className="flex gap-2">
          {p.status === "pending" && (
            <Link
              to={`/problems/${p.id}`}
              className="rounded bg-amber-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-amber-500"
            >
              Run
            </Link>
          )}
          {isSolved && (
            <Link
              to={`/problems/${p.id}`}
              className="rounded bg-stone-600 px-3 py-1.5 text-sm font-medium text-stone-200 hover:bg-stone-500"
            >
              View
            </Link>
          )}
          {p.status === "running" && (
            <Link
              to={`/problems/${p.id}`}
              className="rounded bg-stone-600 px-3 py-1.5 text-sm font-medium text-stone-200 hover:bg-stone-500"
            >
              Progress
            </Link>
          )}
          <button
            type="button"
            onClick={() => onDelete(p.id)}
            className="rounded border border-stone-600 px-3 py-1.5 text-sm text-stone-400 hover:border-red-500 hover:text-red-400"
          >
            Delete
          </button>
        </div>
      </div>
    </div>
  );
}

export default function DashboardPage() {
  const queryClient = useQueryClient();
  const { data: problems = [], isLoading } = useQuery({
    queryKey: ["problems"],
    queryFn: listProblems,
  });
  const deleteMutation = useMutation({
    mutationFn: deleteProblem,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["problems"] }),
  });

  return (
    <div>
      <div className="mb-6 flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-stone-100">Problems</h1>
        <Link
          to="/upload"
          className="rounded bg-amber-500 px-4 py-2 font-medium text-stone-900 hover:bg-amber-400"
        >
          New problem
        </Link>
      </div>
      {isLoading ? (
        <p className="text-stone-500">Loading…</p>
      ) : problems.length === 0 ? (
        <p className="rounded-lg border border-dashed border-stone-600 p-8 text-center text-stone-500">
          No problems yet. Upload a locations CSV and fleet config to get started.
        </p>
      ) : (
        <div className="space-y-3">
          {problems.map((p) => (
            <ProblemCard
              key={p.id}
              p={p}
              onDelete={(id) => deleteMutation.mutate(id)}
            />
          ))}
        </div>
      )}
    </div>
  );
}
