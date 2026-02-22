import { useEffect, useState } from "react";
import { useParams, useLocation } from "react-router-dom";
import { MapContainer, TileLayer, Polyline, Marker, Popup, useMap } from "react-leaflet";
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer } from "recharts";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import {
  api,
  getSolutionById,
  getSolution,
  type SolutionOut,
} from "../api/client";

const ROUTE_COLORS = ["#f59e0b", "#10b981", "#3b82f6", "#ef4444", "#8b5cf6"];

function getSolverLog(problemId: string): Promise<{ iteration: number; lp_bound: number }[]> {
  return api.get(`/problems/${problemId}/solver-log`).then((r) => r.data);
}

export default function ResultsPage() {
  const { solutionId } = useParams<{ solutionId: string }>();
  const location = useLocation();
  const problemId = (location.state as { problemId?: string })?.problemId;
  const [solution, setSolution] = useState<SolutionOut | null>(null);
  const [log, setLog] = useState<{ iteration: number; lp_bound: number }[]>([]);
  const [visibleRoutes, setVisibleRoutes] = useState<Set<number>>(new Set([0, 1]));
  const [highlightRoute, setHighlightRoute] = useState<number | null>(null);

  useEffect(() => {
    if (solutionId) {
      getSolutionById(solutionId).then(setSolution).catch(() => {});
    } else if (problemId) {
      getSolution(problemId).then(setSolution).catch(() => {});
    }
    if (problemId) {
      getSolverLog(problemId).then(setLog).catch(() => setLog([]));
    }
  }, [solutionId, problemId]);

  if (!solution) {
    return (
      <div className="text-stone-500">Loading solution…</div>
    );
  }

  const routes = solution.routes ?? [];
  const depotIcon = new L.Icon({
    iconUrl: "https://raw.githubusercontent.com/pointhi/leaflet-color-markers/master/img/marker-icon-2x-red.png",
    iconSize: [25, 41],
    iconAnchor: [12, 41],
  });
  const defaultIcon = L.icon({
    iconUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png",
    iconRetinaUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png",
    shadowUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png",
    iconSize: [25, 41],
    iconAnchor: [12, 41],
  });

  const allStops = routes.flatMap((r) => r.stops);
  const depot = allStops.find(
    (s) => s.stop_sequence === 0 || routes.some((r) => r.stops[0]?.location_id === s.location_id && s.stop_sequence === 0)
  );
  const center: [number, number] = depot?.latitude && depot?.longitude
    ? [Number(depot.latitude), Number(depot.longitude)]
    : [40.7, -74];

  const polylines = routes.map((route, idx) => {
    const pts: [number, number][] = route.stops
      .filter((s) => s.latitude != null && s.longitude != null)
      .map((s) => [Number(s.latitude), Number(s.longitude)]);
    return { route, pts, idx };
  });

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold text-stone-100">Solution</h1>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-lg border border-stone-700 bg-stone-900/50 p-4">
          <p className="text-sm text-stone-500">Total distance</p>
          <p className="text-xl font-mono text-amber-400">{solution.total_distance ?? "—"}</p>
        </div>
        <div className="rounded-lg border border-stone-700 bg-stone-900/50 p-4">
          <p className="text-sm text-stone-500">Vehicles used</p>
          <p className="text-xl font-mono text-stone-200">{routes.length}</p>
        </div>
        <div className="rounded-lg border border-stone-700 bg-stone-900/50 p-4">
          <p className="text-sm text-stone-500">Dual bound</p>
          <p className="text-xl font-mono text-stone-200">{solution.dual_bound ?? "—"}</p>
        </div>
        <div className="rounded-lg border border-stone-700 bg-stone-900/50 p-4">
          <p className="text-sm text-stone-500">Gap / Iterations</p>
          <p className="text-xl font-mono text-stone-200">
            {solution.optimality_gap != null ? `${(Number(solution.optimality_gap) * 100).toFixed(2)}%` : "—"} / {solution.iterations ?? "—"}
          </p>
        </div>
      </div>
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 rounded-lg overflow-hidden border border-stone-700 bg-stone-900/50">
          <div className="h-[400px] w-full">
            <MapContainer
              center={center}
              zoom={10}
              className="h-full w-full"
              scrollWheelZoom
            >
              <TileLayer
                attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
              />
              {polylines.map(({ pts, idx }) =>
                visibleRoutes.has(idx) && pts.length >= 2 ? (
                  <Polyline
                    key={idx}
                    positions={pts}
                    pathOptions={{
                      color: ROUTE_COLORS[idx % ROUTE_COLORS.length],
                      weight: highlightRoute === idx ? 5 : 3,
                    }}
                  />
                ) : null
              )}
              {routes.flatMap((route, routeIdx) =>
                route.stops.map((stop) =>
                  stop.latitude != null && stop.longitude != null ? (
                    <Marker
                      key={`${routeIdx}-${stop.location_id}-${stop.stop_sequence}`}
                      position={[Number(stop.latitude), Number(stop.longitude)]}
                      icon={stop.stop_sequence === 0 ? depotIcon : defaultIcon}
                    >
                      <Popup>
                        <span className="font-medium">{stop.label ?? stop.location_id}</span>
                        <br />
                        Demand: {stop.demand}
                        {stop.arrival_time_seconds != null && (
                          <> · Arrival: {Math.round(stop.arrival_time_seconds / 60)} min</>
                        )}
                      </Popup>
                    </Marker>
                  ) : null
                )
              )}
            </MapContainer>
          </div>
          <div className="flex flex-wrap gap-2 border-t border-stone-700 p-2">
            {routes.map((_, idx) => (
              <label key={idx} className="flex cursor-pointer items-center gap-2">
                <input
                  type="checkbox"
                  checked={visibleRoutes.has(idx)}
                  onChange={(e) => {
                    setVisibleRoutes((prev) => {
                      const next = new Set(prev);
                      if (e.target.checked) next.add(idx);
                      else next.delete(idx);
                      return next;
                    });
                  }}
                  className="rounded border-stone-600"
                />
                <span
                  className="h-2 w-6 rounded"
                  style={{ backgroundColor: ROUTE_COLORS[idx % ROUTE_COLORS.length] }}
                />
                Vehicle {idx + 1}
              </label>
            ))}
          </div>
        </div>
        <div className="rounded-lg border border-stone-700 bg-stone-900/50 overflow-hidden">
          <p className="border-b border-stone-700 px-4 py-2 font-medium text-stone-300">
            Routes
          </p>
          <div className="max-h-[400px] overflow-y-auto">
            {routes.map((route, idx) => (
              <div
                key={route.id}
                className={`border-b border-stone-700 px-4 py-3 last:border-b-0 ${
                  highlightRoute === idx ? "bg-amber-500/10" : "hover:bg-stone-800/50"
                }`}
                onMouseEnter={() => setHighlightRoute(idx)}
                onMouseLeave={() => setHighlightRoute(null)}
              >
                <p className="font-medium text-stone-200">Vehicle {route.vehicle_index + 1}</p>
                <p className="text-sm text-stone-500">
                  {route.stops.map((s) => s.label ?? s.location_id.slice(0, 8)).join(" → ")}
                </p>
                <p className="mt-1 text-xs text-stone-500">
                  Demand: {route.total_demand} · Distance: {route.total_distance}
                </p>
              </div>
            ))}
          </div>
        </div>
      </div>
      {log.length > 0 && (
        <details className="rounded-lg border border-stone-700 bg-stone-900/50">
          <summary className="cursor-pointer px-4 py-3 font-medium text-stone-300">
            Solver log (dual bound vs iteration)
          </summary>
          <div className="border-t border-stone-700 p-4">
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={log}>
                  <XAxis dataKey="iteration" stroke="#78716c" />
                  <YAxis stroke="#78716c" />
                  <Tooltip contentStyle={{ backgroundColor: "#1c1917", border: "1px solid #44403c" }} />
                  <Line type="monotone" dataKey="lp_bound" stroke="#f59e0b" dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        </details>
      )}
    </div>
  );
}
