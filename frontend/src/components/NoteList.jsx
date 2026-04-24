import { useState } from "react";
import { api } from "../api";

function formatDate(iso) {
  return new Date(iso).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

export function NoteList({ notes, selectedId, onSelect, onSearch }) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState(null);

  async function doSearch(e) {
    e.preventDefault();
    if (!query.trim()) { setResults(null); return; }
    try {
      const data = await api.search(query.trim());
      setResults(data);
      onSearch?.(data);
    } catch {}
  }

  const displayed = results ?? notes;

  return (
    <aside className="note-list">
      <form onSubmit={doSearch} className="search-form">
        <input
          value={query}
          onChange={(e) => { setQuery(e.target.value); if (!e.target.value) setResults(null); }}
          placeholder="Search notes..."
        />
        <button type="submit">Go</button>
      </form>

      <ul>
        {displayed.map((n) => (
          <li
            key={n.id}
            className={n.id === selectedId ? "selected" : ""}
            onClick={() => onSelect(n.id)}
          >
            <span className="note-title">{n.title || "(untitled)"}</span>
            <span className="note-meta">{formatDate(n.created_at)}</span>
            {n.tags?.length > 0 && (
              <div className="tags">
                {n.tags.map((t) => <span key={t} className="tag">{t}</span>)}
              </div>
            )}
          </li>
        ))}
        {displayed.length === 0 && <li className="empty">No notes yet.</li>}
      </ul>
    </aside>
  );
}
