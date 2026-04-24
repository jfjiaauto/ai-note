import { useState, useEffect, useCallback, lazy, Suspense } from "react";
import { NoteInput } from "./components/NoteInput";
import { NoteList } from "./components/NoteList";
import { NoteDetail } from "./components/NoteDetail";
import { api } from "./api";
import "./App.css";

const KnowledgeGraph = lazy(() => import("./components/KnowledgeGraph").then(m => ({ default: m.KnowledgeGraph })));

export default function App() {
  const [notes, setNotes] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [view, setView] = useState("notes"); // "notes" | "graph"
  const [polling, setPolling] = useState(false);
  const [pollMsg, setPollMsg] = useState("");

  const loadNotes = useCallback(async () => {
    try {
      const data = await api.listNotes();
      setNotes(data);
    } catch {}
  }, []);

  useEffect(() => { loadNotes(); }, [loadNotes]);

  function handleCreated(note) {
    loadNotes();
    setSelectedId(note.id);
  }

  async function pollGmail() {
    setPolling(true);
    setPollMsg("");
    try {
      const result = await api.pollGmail();
      setPollMsg(result.imported > 0 ? `${result.imported} new note(s) imported` : "No new emails");
      if (result.imported > 0) loadNotes();
    } catch {
      setPollMsg("Poll failed");
    } finally {
      setPolling(false);
      setTimeout(() => setPollMsg(""), 4000);
    }
  }

  return (
    <div className="app">
      <header className="app-header">
        <span className="logo">AI Note</span>
        <div className="header-right">
          {pollMsg && <span className="poll-msg">{pollMsg}</span>}
          <button className="poll-btn" onClick={pollGmail} disabled={polling}>
            {polling ? "Checking..." : "Check Gmail"}
          </button>
          <nav>
            <button className={view === "notes" ? "active" : ""} onClick={() => setView("notes")}>Notes</button>
            <button className={view === "graph" ? "active" : ""} onClick={() => setView("graph")}>Graph</button>
          </nav>
        </div>
      </header>

      {view === "notes" ? (
        <div className="notes-layout">
          <div className="sidebar">
            <NoteInput onCreated={handleCreated} />
            <NoteList
              notes={notes}
              selectedId={selectedId}
              onSelect={setSelectedId}
            />
          </div>

          <main className="main-panel">
            {selectedId ? (
              <NoteDetail noteId={selectedId} onClose={() => setSelectedId(null)} />
            ) : (
              <div className="placeholder">
                <h2>Your personal knowledge space</h2>
                <p>Write an idea above, or select a note to read and reflect.</p>
                <p>Notes you send to your Gmail label <code>ai-note</code> will appear here automatically.</p>
              </div>
            )}
          </main>
        </div>
      ) : (
        <Suspense fallback={<div className="graph-loading">Loading graph...</div>}>
          <KnowledgeGraph onSelectNote={(id) => { setSelectedId(id); setView("notes"); }} />
        </Suspense>
      )}
    </div>
  );
}
