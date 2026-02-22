import { useEffect, useState, useRef } from "react";
import { useParams, useNavigate } from "react-router-dom";
import {
  getProblem,
  runProblem,
  problemProgressWsUrl,
  getSolution,
} from "../api/client";
import { useQuery } from "@tanstack/react-query";

type StepName = "geocoding" | "matrix" | "solver";
type StepStatus = "pending" | "running" | "complete" | "error";

interface ProgressMsg {
  type: string;
  step?: StepName;
  status?: StepStatus;
  iteration?: number;
  lp_bound?: number;
  diagram_nodes?: number;
  diagram_arcs?: number;
  conflicts_found?: number;
  solution_id?: string;
  message?: string;
}

const steps: StepName[] = ["geocoding", "matrix", "solver"];

export default function ProcessingPage() {
  const { problemId } = useParams<{ problemId: string }>();
  const navigate = useNavigate();
  const [stepStatus, setStepStatus] = useState<Record<StepName, StepStatus>>({
    geocoding: "pending",
    matrix: "pending",
    solver: "pending",
  });
  const [iteration, setIteration] = useState(0);
  const [lpBound, setLpBound] = useState<number | null>(null);
  const [diagramNodes, setDiagramNodes] = useState<number | null>(null);
  const [diagramArcs, setDiagramArcs] = useState<number | null>(null);
  const [conflictsFound, setConflictsFound] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const runStarted = useRef(false);

  const { data: problem } = useQuery({
    queryKey: ["problem", problemId],
    queryFn: () => getProblem(problemId!),
    enabled: !!problemId,
  });

  useEffect(() => {
    if (!problemId || !problem) return;
    if (problem.status === "solved") {
      getSolution(problemId).then((s) => {
        if (s?.id) navigate(`/solutions/${s.id}`, { state: { problemId } });
      }).catch(() => {});
      return;
    }
    if (problem.status !== "pending" && problem.status !== "running") return;

    if (!runStarted.current) {
      runStarted.current = true;
      runProblem(problemId)
        .then((res) => {
          if (res.solution_id) {
            navigate(`/solutions/${res.solution_id}`, { state: { problemId } });
            return;
          }
        })
        .catch((e) => setError(e?.message ?? "Failed to start"));
    }

    if (problem?.status === "solved") return;

    const wsUrl = problemProgressWsUrl(problemId);
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;
    ws.onmessage = (ev) => {
      try {
        const msg: ProgressMsg = JSON.parse(ev.data);
        if (msg.type === "step" && msg.step && msg.status) {
          setStepStatus((prev) => ({ ...prev, [msg.step!]: msg.status! }));
        } else if (msg.type === "iteration") {
          setIteration(msg.iteration ?? 0);
          setLpBound(msg.lp_bound ?? null);
          setDiagramNodes(msg.diagram_nodes ?? null);
          setDiagramArcs(msg.diagram_arcs ?? null);
          setConflictsFound(msg.conflicts_found ?? null);
        } else if (msg.type === "complete" && msg.solution_id) {
          setStepStatus((prev) => ({ ...prev, solver: "complete" }));
          navigate(`/solutions/${msg.solution_id}`, { state: { problemId } });
        } else if (msg.type === "error") {
          setError(msg.message ?? "Solver error");
        }
      } catch {
        // ignore
      }
    };
    ws.onopen = () => {
      setStepStatus((prev) => ({ ...prev, geocoding: "running" }));
    };
    ws.onerror = () => setError("WebSocket error");
    return () => {
      ws.close();
      wsRef.current = null;
    };
  }, [problemId, problem?.status, navigate]);

  if (!problemId) return null;

  return (
    <div className="max-w-2xl">
      <h1 className="mb-6 text-2xl font-semibold text-stone-100">
        Processing
      </h1>
      <div className="space-y-4">
        {steps.map((step) => (
          <div
            key={step}
            className="flex items-center gap-4 rounded-lg border border-stone-700 bg-stone-900/50 px-4 py-3"
          >
            <span
              className={`inline-block h-3 w-3 rounded-full ${
                stepStatus[step] === "complete"
                  ? "bg-emerald-500"
                  : stepStatus[step] === "running"
                    ? "bg-amber-500 animate-pulse"
                    : stepStatus[step] === "error"
                      ? "bg-red-500"
                      : "bg-stone-600"
              }`}
            />
            <span className="capitalize text-stone-300">{step}</span>
            <span className="text-sm text-stone-500">{stepStatus[step]}</span>
          </div>
        ))}
      </div>
      {(stepStatus.solver === "running" || iteration > 0) && (
        <div className="mt-6 rounded-lg border border-stone-700 bg-stone-900/50 p-4">
          <p className="mb-2 font-medium text-stone-300">Solver progress</p>
          <div className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
            <div>
              <span className="text-stone-500">Iteration</span>
              <p className="font-mono text-stone-200">{iteration}</p>
            </div>
            <div>
              <span className="text-stone-500">LP bound</span>
              <p className="font-mono text-stone-200">{lpBound ?? "—"}</p>
            </div>
            <div>
              <span className="text-stone-500">|N|</span>
              <p className="font-mono text-stone-200">{diagramNodes ?? "—"}</p>
            </div>
            <div>
              <span className="text-stone-500">|A|</span>
              <p className="font-mono text-stone-200">{diagramArcs ?? "—"}</p>
            </div>
            <div>
              <span className="text-stone-500">Conflicts</span>
              <p className="font-mono text-stone-200">{conflictsFound ?? "—"}</p>
            </div>
          </div>
        </div>
      )}
      {error && (
        <div className="mt-6 rounded border border-red-500/50 bg-red-500/10 p-4 text-red-400">
          {error}
        </div>
      )}
    </div>
  );
}
