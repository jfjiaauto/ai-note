"""NetworkX knowledge graph: builds from note relationships and tags."""
from __future__ import annotations
from typing import Optional

import networkx as nx
from networkx.algorithms.community import greedy_modularity_communities

_graph: Optional[nx.DiGraph] = None


def get_graph() -> nx.DiGraph:
    global _graph
    if _graph is None:
        _graph = nx.DiGraph()
    return _graph


def rebuild_graph(all_notes: list[dict]) -> dict:
    """Rebuild graph from scratch from all note dicts. Returns serializable graph data."""
    global _graph
    _graph = nx.DiGraph()

    for note in all_notes:
        _graph.add_node(
            note["id"],
            title=note.get("title", ""),
            tags=note.get("tags", []),
            created_at=str(note.get("created_at", "")),
            ai_comment=note.get("ai_comment", "")[:100],
        )

    # Explicit relationships
    for note in all_notes:
        for rel in note.get("relationships", []):
            target = rel.get("target_id")
            if target and _graph.has_node(target):
                _graph.add_edge(note["id"], target, type=rel.get("type", "references"))

    # Implicit tag-based edges (undirected feel via two directed edges)
    tag_to_notes: dict[str, list[str]] = {}
    for note in all_notes:
        for tag in note.get("tags", []):
            tag_to_notes.setdefault(tag, []).append(note["id"])

    for tag, note_ids in tag_to_notes.items():
        for i in range(len(note_ids)):
            for j in range(i + 1, len(note_ids)):
                if not _graph.has_edge(note_ids[i], note_ids[j]):
                    _graph.add_edge(note_ids[i], note_ids[j], type=f"tag:{tag}")

    return serialize_graph()


def add_note_to_graph(note: dict) -> None:
    g = get_graph()
    g.add_node(
        note["id"],
        title=note.get("title", ""),
        tags=note.get("tags", []),
        created_at=str(note.get("created_at", "")),
        ai_comment=note.get("ai_comment", "")[:100],
    )
    for rel in note.get("relationships", []):
        target = rel.get("target_id")
        if target and g.has_node(target):
            g.add_edge(note["id"], target, type=rel.get("type", "references"))


def serialize_graph() -> dict:
    g = get_graph()
    if len(g.nodes) == 0:
        return {"nodes": [], "edges": []}

    # Community detection on undirected projection
    undirected = g.to_undirected()
    communities = list(greedy_modularity_communities(undirected)) if len(undirected.nodes) > 0 else []
    node_community = {}
    for i, community in enumerate(communities):
        for node_id in community:
            node_community[node_id] = i

    nodes = [
        {
            "id": n,
            "title": data.get("title", ""),
            "tags": data.get("tags", []),
            "created_at": data.get("created_at", ""),
            "ai_comment": data.get("ai_comment", ""),
            "community": node_community.get(n, 0),
        }
        for n, data in g.nodes(data=True)
    ]
    edges = [
        {"source": u, "target": v, "type": data.get("type", "references")}
        for u, v, data in g.edges(data=True)
    ]
    return {"nodes": nodes, "edges": edges}
