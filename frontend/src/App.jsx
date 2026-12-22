import { useEffect, useState } from "react";
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid,
  Tooltip, Legend, ResponsiveContainer,
} from "recharts";
import { getLatest, getHistory } from "./api";
import "./App.css";

const REFRESH_MS = 5000;
const RANGES = [
  { label: "Last 5 min", minutes: 5 },
  { label: "Last 15 min", minutes: 15 },
  { label: "Last 1 hour", minutes: 60 },
  { label: "Last 6 hours", minutes: 360 },
];

function status(r) {
  const ageSec = (Date.now() - new Date(r.timestamp).getTime()) / 1000;
  if (ageSec > 30) return "offline";
  if (r.cpu_usage > 85 || r.memory_usage > 90 || r.error_rate > 5) return "warning";
  return "healthy";
}

const timeTick = (t) =>
  new Date(t).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });

function Chart({ title, data, lines, unit }) {
  return (
    <div className="panel">
      <h3>{title}</h3>
      <ResponsiveContainer width="100%" height={240}>
        <LineChart data={data}>
          <CartesianGrid strokeDasharray="3 3" stroke="#2a3140" />
          <XAxis
            dataKey="t" type="number" scale="time"
            domain={["dataMin", "dataMax"]}
            tickFormatter={timeTick} stroke="#8892a6" fontSize={12}
          />
          <YAxis stroke="#8892a6" fontSize={12} unit={unit} />
          <Tooltip
            labelFormatter={timeTick}
            contentStyle={{ background: "#161b26", border: "1px solid #2a3140" }}
          />
          <Legend />
          {lines.map((l) => (
            <Line
              key={l.key} type="monotone" dataKey={l.key} name={l.name}
              stroke={l.color} dot={false} strokeWidth={2} isAnimationActive={false}
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export default function App() {
  const [latest, setLatest] = useState([]);
  const [selected, setSelected] = useState("");
  const [minutes, setMinutes] = useState(15);
  const [history, setHistory] = useState([]);
  const [error, setError] = useState("");
  const [updated, setUpdated] = useState(null);

  // Poll the latest reading per service
  useEffect(() => {
    let alive = true;
    const load = async () => {
      try {
        const data = await getLatest();
        if (!alive) return;
        setLatest(data);
        setSelected((cur) => cur || data[0]?.service_name || "");
        setError("");
        setUpdated(new Date());
      } catch (e) {
        if (alive) setError("Cannot reach the API. Is uvicorn running?");
      }
    };
    load();
    const id = setInterval(load, REFRESH_MS);
    return () => { alive = false; clearInterval(id); };
  }, []);

  // Poll history for the selected service and time range
  useEffect(() => {
    if (!selected) return;
    let alive = true;
    const load = async () => {
      try {
        const rows = await getHistory(selected, minutes);
        if (!alive) return;
        setHistory(rows.map((r) => ({ ...r, t: new Date(r.timestamp).getTime() })));
      } catch (e) {
        if (alive) setError("Cannot load history.");
      }
    };
    load();
    const id = setInterval(load, REFRESH_MS);
    return () => { alive = false; clearInterval(id); };
  }, [selected, minutes]);

  return (
    <div className="app">
      <header>
        <h1>SentinelAI</h1>
        <span className="muted">
          {updated ? `Updated ${updated.toLocaleTimeString()}` : "Loading..."}
        </span>
      </header>

      {error && <div className="error">{error}</div>}

      <section className="cards">
        {latest.map((r) => {
          const s = status(r);
          return (
            <button
              key={r.service_name}
              className={`card ${selected === r.service_name ? "active" : ""}`}
              onClick={() => setSelected(r.service_name)}
            >
              <div className="card-head">
                <strong>{r.service_name}</strong>
                <span className={`badge ${s}`}>{s}</span>
              </div>
              <div className="stats">
                <div><span>CPU</span>{r.cpu_usage.toFixed(1)}%</div>
                <div><span>Memory</span>{r.memory_usage.toFixed(1)}%</div>
                <div><span>Latency</span>{r.response_time.toFixed(0)} ms</div>
                <div><span>Errors</span>{(r.error_rate ?? 0).toFixed(2)}%</div>
              </div>
            </button>
          );
        })}
        {latest.length === 0 && !error && (
          <p className="muted">No data yet. Start the sample agents.</p>
        )}
      </section>

      <section className="filters">
        <label>
          Service
          <select value={selected} onChange={(e) => setSelected(e.target.value)}>
            {latest.map((r) => (
              <option key={r.service_name}>{r.service_name}</option>
            ))}
          </select>
        </label>
        <label>
          Time range
          <select value={minutes} onChange={(e) => setMinutes(Number(e.target.value))}>
            {RANGES.map((r) => (
              <option key={r.minutes} value={r.minutes}>{r.label}</option>
            ))}
          </select>
        </label>
        <span className="muted">{history.length} data points</span>
      </section>

      <section className="charts">
        <Chart
          title="CPU and memory usage" unit="%" data={history}
          lines={[
            { key: "cpu_usage", name: "CPU", color: "#5b9dff" },
            { key: "memory_usage", name: "Memory", color: "#f5a524" },
          ]}
        />
        <Chart
          title="Response time" unit=" ms" data={history}
          lines={[{ key: "response_time", name: "Latency", color: "#3ecf8e" }]}
        />
        <Chart
          title="Error rate" unit="%" data={history}
          lines={[{ key: "error_rate", name: "Errors", color: "#ef5b5b" }]}
        />
      </section>
    </div>
  );
}
