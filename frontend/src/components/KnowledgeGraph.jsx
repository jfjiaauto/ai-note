import { useEffect, useRef, useState } from "react";
import { ForceGraph3D } from "react-force-graph";
import { api } from "../api";

const COMMUNITY_COLORS = [
  "#6366f1", "#ec4899", "#f59e0b", "#10b981",
  "#3b82f6", "#ef4444", "#8b5cf6", "#14b8a6",
];

export function KnowledgeGraph({ onSelectNote }) {
  const [graphData, setGraphData] = useState({ nodes: [], links: [] });
  const [loading, setLoading] = useState(true);
  const fgRef = useRef();

  useEffect(() => {
    api.getGraph()
      .then((data) => {
        setGraphData({
          nodes: data.nodes.map((n) => ({ ...n })),
          links: data.edges.map((e) => ({ source: e.source, target: e.target, type: e.type })),
        });
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="graph-loading">Loading graph...</div>;
  if (graphData.nodes.length === 0)
    return <div className="graph-empty">Add more notes to see the knowledge graph.</div>;

  return (
    <div className="knowledge-graph">
      <ForceGraph3D
        ref={fgRef}
        graphData={graphData}
        nodeLabel={(n) => `${n.title}\n${n.tags?.join(", ")}`}
        nodeColor={(n) => COMMUNITY_COLORS[n.community % COMMUNITY_COLORS.length]}
        linkColor={() => "rgba(255,255,255,0.2)"}
        linkDirectionalArrowLength={3}
        linkDirectionalArrowRelPos={1}
        onNodeClick={(node) => onSelectNote?.(node.id)}
        nodeRelSize={5}
        backgroundColor="#0f172a"
      />
    </div>
  );
}
