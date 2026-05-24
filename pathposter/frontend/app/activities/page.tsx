"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Activity, apiClient } from "@/lib/api";

function formatDistance(m: number | null) {
  if (!m) return "—";
  return `${(m / 1000).toFixed(2)} km`;
}

function formatDuration(s: number | null) {
  if (!s) return "—";
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  return h > 0 ? `${h}h ${m}m` : `${m}m`;
}

export default function ActivitiesPage() {
  const [activities, setActivities] = useState<Activity[]>([]);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      await apiClient.me();
      const rows = await apiClient.listActivities();
      setActivities(rows);
    } catch {
      window.location.href = "/";
      return;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function sync() {
    setSyncing(true);
    setError(null);
    try {
      await apiClient.syncActivities();
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Sync failed");
    } finally {
      setSyncing(false);
    }
  }

  return (
    <main className="container">
      <h1>Your activities</h1>
      <p className="status">Sync from Strava, then pick one to design a poster.</p>

      <button className="btn" onClick={sync} disabled={syncing}>
        {syncing ? "Syncing…" : "Sync from Strava"}
      </button>

      {error && <p className="error">{error}</p>}
      {loading && <p className="status">Loading…</p>}

      {!loading &&
        activities.map((a) => <ActivityCard key={a.id} activity={a} />)}

      {!loading && activities.length === 0 && (
        <p className="status">No activities yet. Click sync after connecting Strava.</p>
      )}
    </main>
  );
}

function ActivityCard({ activity: a }: { activity: Activity }) {
  return (
    <div className="card">
      <strong>{a.name}</strong>
      <div className="status">
        {a.sport_type || "Activity"} · {formatDistance(a.distance_m)} · {formatDuration(a.moving_time_s)}
        {!a.has_route && " · no GPS route"}
      </div>
      {a.has_route ? (
        <Link className="btn" href={`/editor/${a.id}`} style={{ marginTop: "0.75rem", display: "inline-block" }}>
          Create poster
        </Link>
      ) : (
        <p className="status">Indoor or manual activities are skipped.</p>
      )}
    </div>
  );
}
