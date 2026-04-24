import { useState, useEffect, useRef } from "react";
import { api } from "../api";

function formatDate(iso) {
  return new Date(iso).toLocaleString("en-US", { dateStyle: "medium", timeStyle: "short" });
}

export function NoteDetail({ noteId, onClose, onUpdated }) {
  const [note, setNote] = useState(null);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState(false);
  const [editTitle, setEditTitle] = useState("");
  const [editContent, setEditContent] = useState("");
  const [saving, setSaving] = useState(false);
  const [chatMsg, setChatMsg] = useState("");
  const [chatLoading, setChatLoading] = useState(false);
  const dialogueEndRef = useRef(null);

  useEffect(() => {
    if (!noteId) return;
    setLoading(true);
    setEditing(false);
    api.getNote(noteId).then(setNote).finally(() => setLoading(false));
  }, [noteId]);

  useEffect(() => {
    dialogueEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [note?.dialogue]);

  function startEdit() {
    setEditTitle(note.title || "");
    setEditContent(note.content || "");
    setEditing(true);
  }

  async function saveEdit() {
    if (!editContent.trim()) return;
    setSaving(true);
    try {
      const updated = await api.updateNote(note.id, editTitle, editContent);
      setNote(updated);
      setEditing(false);
      onUpdated?.();
    } finally {
      setSaving(false);
    }
  }

  async function sendChat(e) {
    e.preventDefault();
    if (!chatMsg.trim() || !note) return;
    setChatLoading(true);
    try {
      const { dialogue } = await api.chat(note.id, chatMsg.trim());
      setChatMsg("");
      setNote((prev) => ({ ...prev, dialogue }));
    } finally {
      setChatLoading(false);
    }
  }

  if (loading) return <div className="note-detail loading">Loading...</div>;
  if (!note) return null;

  return (
    <div className="note-detail">
      <div className="detail-header">
        {editing ? (
          <input
            className="edit-title-input"
            value={editTitle}
            onChange={(e) => setEditTitle(e.target.value)}
            placeholder="Title"
          />
        ) : (
          <h2>{note.title || "(untitled)"}</h2>
        )}
        <div className="header-actions">
          {editing ? (
            <>
              <button className="save-btn" onClick={saveEdit} disabled={saving || !editContent.trim()}>
                {saving ? "Saving..." : "Save"}
              </button>
              <button className="cancel-btn" onClick={() => setEditing(false)}>Cancel</button>
            </>
          ) : (
            <button className="edit-btn" onClick={startEdit}>Edit</button>
          )}
          <button className="close-btn" onClick={onClose}>✕</button>
        </div>
      </div>

      <div className="meta">
        <span>{formatDate(note.created_at)}</span>
        <span className="source-badge">{note.source}</span>
        {note.tags?.map((t) => <span key={t} className="tag">{t}</span>)}
      </div>

      {editing ? (
        <textarea
          className="edit-content-input"
          value={editContent}
          onChange={(e) => setEditContent(e.target.value)}
          rows={10}
        />
      ) : (
        <div className="note-content">{note.content}</div>
      )}

      {note.ai_comment && (
        <div className="ai-comment">
          <strong>AI reflection</strong>
          <p>{note.ai_comment}</p>
        </div>
      )}

      {note.entities && (
        <div className="entities">
          {note.entities.concepts?.length > 0 && (
            <div><strong>Concepts:</strong> {note.entities.concepts.join(", ")}</div>
          )}
          {note.entities.people?.length > 0 && (
            <div><strong>People:</strong> {note.entities.people.join(", ")}</div>
          )}
          {note.entities.references?.length > 0 && (
            <div><strong>References:</strong> {note.entities.references.join(", ")}</div>
          )}
        </div>
      )}

      <div className="dialogue-section">
        <h3>Dialogue</h3>
        {note.dialogue?.length === 0 && (
          <p className="empty">Start a conversation with Claude about this note.</p>
        )}
        <div className="dialogue-history">
          {note.dialogue?.map((turn, i) => (
            <div key={i} className={`turn turn-${turn.role}`}>
              <span className="turn-role">{turn.role === "user" ? "You" : "Claude"}</span>
              <p>{turn.content}</p>
            </div>
          ))}
          <div ref={dialogueEndRef} />
        </div>

        <form onSubmit={sendChat} className="chat-form">
          <input
            value={chatMsg}
            onChange={(e) => setChatMsg(e.target.value)}
            placeholder="Ask Claude about this note..."
            disabled={chatLoading}
          />
          <button type="submit" disabled={chatLoading || !chatMsg.trim()}>
            {chatLoading ? "..." : "Send"}
          </button>
        </form>
      </div>
    </div>
  );
}
