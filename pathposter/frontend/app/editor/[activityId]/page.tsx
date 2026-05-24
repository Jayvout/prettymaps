"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { Render, apiClient } from "@/lib/api";

const POLL_MS = 2000;

export default function EditorPage() {
  const params = useParams();
  const activityId = params.activityId as string;

  const [presets, setPresets] = useState<string[]>(["default"]);
  const [preset, setPreset] = useState("minimal");
  const [routeColor, setRouteColor] = useState("#FF5E5B");
  const [routeWidth, setRouteWidth] = useState(2.5);
  const [render, setRender] = useState<Render | null>(null);
  const [previewBlobUrl, setPreviewBlobUrl] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    apiClient.listPresets().then((r) => setPresets(r.presets)).catch(() => {});
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
      if (previewBlobUrl) URL.revokeObjectURL(previewBlobUrl);
    };
  }, [previewBlobUrl]);

  const loadPreviewImage = useCallback(async (previewPath: string) => {
    const res = await fetch(previewPath, { credentials: "include" });
    if (!res.ok) throw new Error("Failed to load preview");
    const blob = await res.blob();
    setPreviewBlobUrl((prev) => {
      if (prev) URL.revokeObjectURL(prev);
      return URL.createObjectURL(blob);
    });
  }, []);

  const pollRender = useCallback(
    (renderId: string) => {
      if (pollRef.current) clearInterval(pollRef.current);

      pollRef.current = setInterval(async () => {
        try {
          const data = await apiClient.getRender(renderId);
          setRender(data);
          if (data.status === "ready" && data.preview_url) {
            await loadPreviewImage(data.preview_url);
            if (pollRef.current) clearInterval(pollRef.current);
            pollRef.current = null;
            setBusy(false);
          }
          if (data.status === "failed") {
            if (pollRef.current) clearInterval(pollRef.current);
            pollRef.current = null;
            setBusy(false);
          }
        } catch (e) {
          setError(e instanceof Error ? e.message : "Poll failed");
          setBusy(false);
          if (pollRef.current) clearInterval(pollRef.current);
        }
      }, POLL_MS);
    },
    [loadPreviewImage],
  );

  async function generate() {
    setBusy(true);
    setError(null);
    setRender(null);
    setPreviewBlobUrl((prev) => {
      if (prev) URL.revokeObjectURL(prev);
      return null;
    });

    try {
      const created = await apiClient.createRender({
        activity_id: activityId,
        preset,
        route_color: routeColor,
        route_width: routeWidth,
      });
      setRender({
        id: created.id,
        activity_id: activityId,
        preset,
        route_color: routeColor,
        route_width: routeWidth,
        status: created.status,
        preview_url: null,
        error: null,
      });
      pollRender(created.id);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Render failed");
      setBusy(false);
    }
  }

  async function downloadPng() {
    if (!render?.preview_url) return;
    const res = await fetch(render.preview_url, { credentials: "include" });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `pathposter-${render.id}.png`;
    a.click();
    URL.revokeObjectURL(url);
  }

  const statusLabel =
    render?.status === "queued"
      ? "Queued…"
      : render?.status === "processing"
        ? "Rendering map (OSM fetch may take 1–3 min)…"
        : render?.status === "ready"
          ? "Ready"
          : render?.status === "failed"
            ? "Failed"
            : "";

  return (
    <main className="container">
      <Link href="/activities" className="status">
        ← Back to activities
      </Link>
      <h1>Poster editor</h1>

      <label>
        Preset
        <select value={preset} onChange={(e) => setPreset(e.target.value)} disabled={busy}>
          {presets.map((p) => (
            <option key={p} value={p}>
              {p}
            </option>
          ))}
        </select>
      </label>

      <label>
        Route color
        <input type="color" value={routeColor} onChange={(e) => setRouteColor(e.target.value)} disabled={busy} />
      </label>

      <label>
        Route width ({routeWidth})
        <input
          type="range"
          min={0.5}
          max={8}
          step={0.5}
          value={routeWidth}
          onChange={(e) => setRouteWidth(Number(e.target.value))}
          disabled={busy}
        />
      </label>

      <button className="btn" onClick={generate} disabled={busy} style={{ marginTop: "1.25rem" }}>
        {busy ? "Generating…" : "Generate preview"}
      </button>

      {statusLabel && <p className="status">{statusLabel}</p>}
      {render?.error && <p className="error">{render.error}</p>}
      {error && <p className="error">{error}</p>}

      {previewBlobUrl && (
        <>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img className="preview" src={previewBlobUrl} alt="Poster preview" />
          <EditorActions downloadPng={downloadPng} />
        </>
      )}
    </main>
  );
}

function EditorActions({ downloadPng }: { downloadPng: () => void }) {
  return (
    <div style={{ marginTop: "1rem", display: "flex", gap: "0.75rem" }}>
      <button className="btn" onClick={downloadPng}>
        Download PNG
      </button>
      <button className="btn secondary" disabled title="Stripe stub">
        HD export (soon)
      </button>
    </div>
  );
}
