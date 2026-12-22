const API = "http://127.0.0.1:8000/api/v1";

export async function getLatest() {
  const res = await fetch(`${API}/metrics/latest`);
  if (!res.ok) throw new Error(`Latest request failed: ${res.status}`);
  return res.json();
}

export async function getHistory(service, minutes) {
  const start = new Date(Date.now() - minutes * 60000).toISOString();
  const params = new URLSearchParams({
    service_name: service,
    start,
    limit: "5000",
  });
  const res = await fetch(`${API}/metrics?${params}`);
  if (!res.ok) throw new Error(`History request failed: ${res.status}`);
  const rows = await res.json();
  return rows.reverse(); // API returns newest first; charts need oldest first
}
