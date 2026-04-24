import { useState } from "react";
import { api } from "../api";

export function NoteInput({ onCreated }) {
  const [text, setText] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function submit(e) {
    e.preventDefault();
    if (!text.trim()) return;
    setLoading(true);
    setError("");
    try {
      const note = await api.createNote(text.trim());
      setText("");
      onCreated(note);
    } catch (err) {
      setError("Failed to save note. Is the backend running?");
    } finally {
      setLoading(false);
    }
  }

  return (
    <form onSubmit={submit} className="note-input">
      <textarea
        value={text}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => { if (e.key === "Enter" && e.metaKey) submit(e); }}
        placeholder="Capture an idea... (Cmd+Enter to save)"
        rows={4}
        disabled={loading}
      />
      {error && <p className="error">{error}</p>}
      <button type="submit" disabled={loading || !text.trim()}>
        {loading ? "Saving..." : "Save note"}
      </button>
    </form>
  );
}
