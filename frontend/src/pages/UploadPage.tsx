import { useState, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { useDropzone } from "react-dropzone";
import { createProblem } from "../api/client";

export default function UploadPage() {
  const navigate = useNavigate();
  const [file, setFile] = useState<File | null>(null);
  const [numVehicles, setNumVehicles] = useState(2);
  const [vehicleCapacity, setVehicleCapacity] = useState(10);
  const [problemName, setProblemName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [validationDetails, setValidationDetails] = useState<string[]>([]);
  const [submitting, setSubmitting] = useState(false);

  const onDrop = useCallback((accepted: File[]) => {
    setFile(accepted[0] ?? null);
    setError(null);
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      "text/csv": [".csv"],
      "application/csv": [".csv"],
      "text/plain": [".csv"],
    },
    maxFiles: 1,
    disabled: submitting,
  });

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setValidationDetails([]);
    if (!file) {
      setError("Please upload a locations CSV.");
      return;
    }
    if (numVehicles < 1 || vehicleCapacity <= 0) {
      setError("Number of vehicles and capacity must be positive.");
      return;
    }
    setSubmitting(true);
    try {
      const { problem_id } = await createProblem(
        file,
        numVehicles,
        vehicleCapacity,
        problemName || undefined
      );
      navigate(`/problems/${problem_id}`);
    } catch (err: unknown) {
      const ax = err as { response?: { status?: number; data?: unknown }; message?: string };
      const res = ax.response?.data;
      const status = ax.response?.status;
      let message = "Upload failed.";
      let details: string[] = [];
      if (typeof res === "object" && res !== null && "detail" in res) {
        const d = res.detail as unknown;
        if (typeof d === "object" && d !== null && "message" in d && "details" in d) {
          message = (d as { message?: string }).message ?? message;
          details = ((d as { details?: string[] }).details ?? []) as string[];
        } else if (Array.isArray(d)) {
          details = (d as { msg?: string }[]).map((x) => x.msg ?? String(x));
          message = status === 422 ? "Invalid form data." : message;
        } else if (typeof d === "string") {
          message = d;
        }
      }
      if (status && status >= 500) message = `Server error (${status}). ${message}`;
      if (ax.message && !res) message = `Network error: ${ax.message}`;
      setError(message);
      setValidationDetails(details);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="max-w-2xl">
      <h1 className="mb-6 text-2xl font-semibold text-stone-100">
        Upload problem
      </h1>
      <form onSubmit={handleSubmit} className="space-y-6">
        <div>
          <label className="mb-2 block text-sm font-medium text-stone-400">
            Locations CSV
          </label>
          <div
            {...getRootProps()}
            className={`cursor-pointer rounded-lg border-2 border-dashed p-8 text-center transition-colors ${
              isDragActive ? "border-amber-500 bg-amber-500/10" : "border-stone-600 hover:border-stone-500"
            }`}
          >
            <input {...getInputProps()} />
            {file ? (
              <p className="text-stone-300">{file.name}</p>
            ) : (
              <p className="text-stone-500">
                Drag and drop a CSV here, or click to select. Required columns:
                location_id, address (or lat/lng), demand, is_depot.
              </p>
            )}
          </div>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-2 block text-sm font-medium text-stone-400">
              Number of vehicles (K)
            </label>
            <input
              type="number"
              min={1}
              value={numVehicles}
              onChange={(e) => setNumVehicles(Number(e.target.value))}
              className="w-full rounded border border-stone-600 bg-stone-800 px-3 py-2 text-stone-100"
            />
          </div>
          <div>
            <label className="mb-2 block text-sm font-medium text-stone-400">
              Vehicle capacity (Q)
            </label>
            <input
              type="number"
              min={0.01}
              step="any"
              value={vehicleCapacity}
              onChange={(e) => setVehicleCapacity(Number(e.target.value))}
              className="w-full rounded border border-stone-600 bg-stone-800 px-3 py-2 text-stone-100"
            />
          </div>
        </div>
        <div>
          <label className="mb-2 block text-sm font-medium text-stone-400">
            Problem name (optional)
          </label>
          <input
            type="text"
            value={problemName}
            onChange={(e) => setProblemName(e.target.value)}
            placeholder="e.g. Monday deliveries"
            className="w-full rounded border border-stone-600 bg-stone-800 px-3 py-2 text-stone-100"
          />
        </div>
        {error && (
          <div className="rounded border border-red-500/50 bg-red-500/10 p-4 text-red-400">
            <p>{error}</p>
            {validationDetails.length > 0 && (
              <ul className="mt-2 list-inside list-disc text-sm">
                {validationDetails.map((d, i) => (
                  <li key={i}>{d}</li>
                ))}
              </ul>
            )}
          </div>
        )}
        <div className="rounded border border-stone-600 bg-stone-900/50 p-4 text-sm text-stone-500">
          <p className="font-medium text-stone-400">Validation rules</p>
          <ul className="mt-1 list-inside list-disc">
            <li>Exactly one row must have is_depot = true</li>
            <li>All demands ≥ 0; total demand ≤ K × Q</li>
            <li>Each row: valid address or both latitude and longitude</li>
          </ul>
          <p className="mt-3 font-medium text-stone-400">Algorithm constraints</p>
          <ul className="mt-1 list-inside list-disc">
            <li>Homogeneous fleet (same capacity Q for all vehicles)</li>
            <li>Single depot; no time windows</li>
            <li>Practical for ~75 stops; use heuristic mode beyond ~100</li>
          </ul>
        </div>
        <button
          type="submit"
          disabled={!file || submitting}
          className="rounded bg-amber-500 px-4 py-2 font-medium text-stone-900 disabled:opacity-50 hover:bg-amber-400 disabled:hover:bg-amber-500"
        >
          {submitting ? "Creating…" : "Create and run"}
        </button>
      </form>
    </div>
  );
}
