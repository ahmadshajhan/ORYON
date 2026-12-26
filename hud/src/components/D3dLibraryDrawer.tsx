import { useEffect, useState } from "react";

interface AssetEntry {
  name: string;
  url: string;
  mb: number;
}

export function D3dLibraryDrawer({
  open,
  onClose,
  onSpawn,
  activeUrl,
}: {
  open: boolean;
  onClose: () => void;
  onSpawn: (url: string | null) => void;
  activeUrl: string | null;
}) {
  const [items, setItems] = useState<AssetEntry[]>([]);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!open || items.length > 0) return;
    setLoading(true);
    fetch("/api/d3d/catalog")
      .then((r) => r.json())
      .then((d) => {
        setItems(Array.isArray(d.library) ? d.library : []);
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [open, items.length]);

  if (!open) return null;

  const filtered = items.filter((it) => it.name.toLowerCase().includes(query.trim().toLowerCase()));

  return (
    <div
      className="hud-panel font-hud"
      style={{
        position: "fixed",
        top: 128,
        right: 16,
        width: 310,
        maxHeight: "62vh",
        zIndex: 60,
        display: "flex",
        flexDirection: "column",
        padding: 12,
        gap: 8,
        background: "rgba(5, 11, 24, 0.90)",
        border: "1px solid rgba(245, 158, 11, 0.45)",
        borderRadius: 12,
      }}
    >
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <span style={{ color: "#FBBF24", fontSize: 12, fontWeight: 700 }}>
          D:\3d ASSET LIBRARY ({items.length})
        </span>
        <button
          onClick={onClose}
          style={{ background: "transparent", color: "#94A3B8", border: "none", cursor: "pointer", fontSize: 14 }}
        >
          ✕
        </button>
      </div>
      <input
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder="Search 140 GLB models..."
        style={{
          padding: "5px 8px",
          borderRadius: 6,
          background: "rgba(15, 23, 42, 0.9)",
          color: "#F1F5F9",
          border: "1px solid rgba(56, 189, 248, 0.35)",
          fontSize: 11,
        }}
      />
      {activeUrl && (
        <button
          onClick={() => onSpawn(null)}
          style={{
            padding: "4px 8px",
            borderRadius: 6,
            background: "rgba(248, 113, 113, 0.2)",
            color: "#FCA5A5",
            border: "1px solid #F87171",
            cursor: "pointer",
            fontSize: 10,
          }}
        >
          CLEAR SPAWNED MODEL
        </button>
      )}
      <div style={{ overflowY: "auto", display: "flex", flexDirection: "column", gap: 4 }}>
        {loading && <div style={{ color: "#94A3B8", fontSize: 11 }}>Loading catalog...</div>}
        {filtered.slice(0, 140).map((it) => (
          <button
            key={it.name}
            onClick={() => onSpawn(it.url)}
            style={{
              textAlign: "left",
              padding: "5px 8px",
              borderRadius: 6,
              background: activeUrl === it.url ? "rgba(34, 211, 238, 0.25)" : "rgba(30, 41, 59, 0.55)",
              color: "#E2E8F0",
              border: activeUrl === it.url ? "1px solid #22D3EE" : "1px solid rgba(148, 163, 184, 0.2)",
              cursor: "pointer",
              fontSize: 10,
              display: "flex",
              justifyContent: "space-between",
              gap: 6,
            }}
          >
            <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{it.name}</span>
            <span style={{ color: "#94A3B8", flexShrink: 0 }}>{it.mb}MB</span>
          </button>
        ))}
      </div>
    </div>
  );
}
