const BASE = "http://localhost:8000";

async function req(method, path, body) {
  const opts = { method, headers: { "Content-Type": "application/json" } };
  if (body !== undefined) opts.body = JSON.stringify(body);
  const res = await fetch(BASE + path, opts);
  if (!res.ok) throw new Error(`${method} ${path} → ${res.status}`);
  return res.json();
}

export const api = {
  createNote: (content, title = "") => req("POST", "/notes", { content, title }),
  listNotes: (limit = 50) => req("GET", `/notes?limit=${limit}`),
  getNote: (id) => req("GET", `/notes/${id}`),
  chat: (id, message) => req("POST", `/notes/${id}/chat`, { message }),
  search: (q) => req("GET", `/search?q=${encodeURIComponent(q)}`),
  getGraph: () => req("GET", "/graph"),
  rebuildGraph: () => req("POST", "/graph/rebuild"),
  pollGmail: () => req("POST", "/gmail/poll"),
  updateNote: (id, title, content) => req("PATCH", `/notes/${id}`, { title, content }),
};
