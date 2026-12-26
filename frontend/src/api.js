const API = "http://127.0.0.1:8000/api/v1";

export async function getLatest() {
  const res = await fetch(`${API}/metrics/latest`);
  if (!res.ok) throw new Error(`Latest request failed: ${res.status}`);
  return res.json();
}

export async function getHistory(service, minutes) {
  const params = new URLSearchParams({
    service_name: service,
    minutes: String(minutes),
  });
  const res = await fetch(`${API}/metrics/series?${params}`);
  if (!res.ok) throw new Error(`History request failed: ${res.status}`);
  return res.json(); // already oldest-first, aggregated by the server
}
