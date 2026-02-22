import axios from "axios";

const apiBase = import.meta.env.VITE_API_URL
  ? String(import.meta.env.VITE_API_URL).replace(/\/$/, "")
  : "/api";

export const api = axios.create({
  baseURL: apiBase,
  headers: { "Content-Type": "application/json" },
});

export const wsBase = import.meta.env.VITE_WS_URL
  ? String(import.meta.env.VITE_WS_URL).replace(/^http/, "ws")
  : (typeof window !== "undefined"
      ? `${window.location.protocol === "https:" ? "wss:" : "ws:"}//${window.location.host}`
      : "ws://localhost:8000");

export function problemProgressWsUrl(problemId: string): string {
  const base = wsBase.replace(/\/$/, "");
  return `${base}/ws/problems/${problemId}/progress`;
}

export interface ProblemStatus {
  id: string;
  name: string | null;
  status: string;
  num_vehicles: number;
  vehicle_capacity: number;
  created_at: string;
  solved_at: string | null;
}

export interface RouteStopOut {
  location_id: string;
  label: string | null;
  address: string | null;
  latitude: number | null;
  longitude: number | null;
  demand: number;
  stop_sequence: number;
  arrival_time_seconds: number | null;
}

export interface RouteOut {
  id: string;
  vehicle_index: number;
  total_demand: number;
  total_distance: number;
  stop_count: number;
  stops: RouteStopOut[];
}

export interface SolutionOut {
  id: string;
  total_distance: number | null;
  dual_bound: number | null;
  optimality_gap: number | null;
  iterations: number | null;
  solver_status: string | null;
  created_at: string;
  routes: RouteOut[];
}

export async function createProblem(
  file: File,
  numVehicles: number,
  vehicleCapacity: number,
  problemName?: string
): Promise<{ problem_id: string }> {
  const form = new FormData();
  form.append("locations_file", file);
  form.append("num_vehicles", String(numVehicles));
  form.append("vehicle_capacity", String(vehicleCapacity));
  if (problemName) form.append("problem_name", problemName);
  const { data } = await axios.post(`${apiBase}/problems`, form, {
    headers: { Accept: "application/json" },
  });
  return data;
}

export async function getProblem(problemId: string): Promise<ProblemStatus> {
  const { data } = await api.get(`/problems/${problemId}`);
  return data;
}

export async function listProblems(): Promise<ProblemStatus[]> {
  const { data } = await api.get("/problems");
  return data;
}

export async function deleteProblem(problemId: string): Promise<void> {
  await api.delete(`/problems/${problemId}`);
}

export async function runProblem(
  problemId: string
): Promise<{ task_id?: string; solution_id?: string }> {
  const { data } = await api.post(`/problems/${problemId}/run`);
  return data;
}

export async function getSolution(problemId: string): Promise<SolutionOut> {
  const { data } = await api.get(`/problems/${problemId}/solution`);
  return data;
}

export async function getSolutionById(solutionId: string): Promise<SolutionOut> {
  const { data } = await api.get(`/solutions/${solutionId}`);
  return data;
}

export async function getTaskStatus(taskId: string): Promise<{
  task_id: string;
  status: string;
  result?: string;
  error?: string;
}> {
  const { data } = await api.get(`/tasks/${taskId}`);
  return data;
}
