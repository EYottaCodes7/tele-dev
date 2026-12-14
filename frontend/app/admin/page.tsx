"use client";

import { useCallback, useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { api, type Meta } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Empty, ErrorNote, Field, Loading, Time } from "@/components/ui";

type Stats = { users: number; posts: number; comments: number; feed_items: number; open_reports: number; sources_with_errors: { id: number; handle: string; error: string }[] };
type Source = { id: number; handle: string; title: string; access_mode: string; enabled: boolean; last_synced_at: string | null; last_error: string | null; items: number };
type Report = { id: number; target_type: string; target_id: number; reason: string; details: string | null; created_at: string; preview: Record<string, string | number> | null };
type Fb = { id: number; message: string; contact: string | null; created_at: string };

export default function AdminPage() {
  const { ready, me } = useAuth();
  const [stats, setStats] = useState<Stats | null>(null);
  const [sources, setSources] = useState<Source[]>([]);
  const [reports, setReports] = useState<Report[]>([]);
  const [feedback, setFeedback] = useState<Fb[]>([]);
  const [meta, setMeta] = useState<Meta | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [form, setForm] = useState({ handle: "", title: "", access_mode: "mtproto", default_category: "" });

  const load = useCallback(async () => {
    setError(null);
    try {
      const [s, so, r, f] = await Promise.all([
        api<Stats>("/admin/stats"), api<Source[]>("/admin/sources"),
        api<{ reports: Report[] }>("/admin/reports"), api<{ feedback: Fb[] }>("/admin/feedback"),
      ]);
      setStats(s); setSources(so); setReports(r.reports); setFeedback(f.feedback);
    } catch (e) { setError((e as Error).message); }
  }, []);

  useEffect(() => { if (me?.role === "admin") { load(); api<Meta>("/meta").then(setMeta).catch(() => {}); } }, [me, load]);

  if (!ready) return <Loading />;
  if (me?.role !== "admin") return <Empty title="Admins only.">This page isn&apos;t available for your account.</Empty>;

  const run = async (fn: () => Promise<unknown>, ok: string) => {
    setError(null); setNote(null);
    try { await fn(); setNote(ok); await load(); } catch (e) { setError((e as Error).message); }
  };
  const add = (e: React.FormEvent) => {
    e.preventDefault();
    run(() => api("/admin/sources", { method: "POST", body: { ...form, default_category: form.default_category || null } }), "Source added.")
      .then(() => setForm({ handle: "", title: "", access_mode: "mtproto", default_category: "" }));
  };

  return (
    <div className="stack">
      <div className="page-head"><h1>Admin</h1><p>Sources, reports and feedback.</p></div>
      <ErrorNote error={error} />
      {note && <p className="muted" role="status">{note}</p>}

      {stats && (
        <div className="kpis">
          {([["Members", stats.users], ["Posts", stats.posts], ["Comments", stats.comments], ["Feed items", stats.feed_items], ["Open reports", stats.open_reports]] as const).map(([k, v]) => (
            <div className="card" key={k}><div className="muted small">{k}</div><div className="kpi">{v}</div></div>
          ))}
        </div>
      )}

      <section className="card" aria-labelledby="src-h">
        <h2 id="src-h">Sources</h2>
        {sources.length === 0 ? <Empty title="No sources yet.">Add a channel below.</Empty> : (
          <div style={{ overflowX: "auto" }}>
            <table className="table">
              <thead><tr><th>Channel</th><th>Mode</th><th>Items</th><th>Last sync</th><th>Status</th><th /></tr></thead>
              <tbody>
                {sources.map((s) => (
                  <tr key={s.id}>
                    <td><b>{s.title}</b><br /><span className="muted small">@{s.handle}</span></td>
                    <td>{s.access_mode}</td>
                    <td>{s.items}</td>
                    <td>{s.last_synced_at ? <Time iso={s.last_synced_at} /> : "Never"}</td>
                    <td>{s.last_error ? <span className="pill" style={{ color: "var(--danger)" }}>{s.last_error}</span> : s.enabled ? <span className="pill">Active</span> : <span className="pill off">Paused</span>}</td>
                    <td>
                      <div className="row">
                        <button onClick={() => run(() => api(`/admin/sources/${s.id}/sync`, { method: "POST" }), `Synced @${s.handle}.`)}><RefreshCw className="icon" aria-hidden="true" />Sync</button>
                        <button onClick={() => run(() => api(`/admin/sources/${s.id}`, { method: "PATCH", body: { enabled: !s.enabled } }), s.enabled ? "Paused." : "Resumed.")}>{s.enabled ? "Pause" : "Resume"}</button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <form onSubmit={add} style={{ marginTop: 16 }}>
          <h3>Add a source</h3>
          <p className="muted small">Only add channels you own or have permission to read.</p>
          <Field id="handle" label="Channel handle"><input id="handle" required placeholder="@my_channel" value={form.handle} onChange={(e) => setForm({ ...form, handle: e.target.value })} /></Field>
          <Field id="title" label="Display name"><input id="title" required value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></Field>
          <Field id="mode" label="Access mode">
            <select id="mode" value={form.access_mode} onChange={(e) => setForm({ ...form, access_mode: e.target.value })}>
              <option value="mtproto">Reader account (mtproto)</option><option value="bot">Bot (channel admin)</option><option value="fixture">Fixture (testing)</option>
            </select>
          </Field>
          <Field id="cat" label="Default category (optional)">
            <select id="cat" value={form.default_category} onChange={(e) => setForm({ ...form, default_category: e.target.value })}>
              <option value="">Detect automatically</option>
              {(meta?.categories ?? []).map((c) => <option key={c.key} value={c.key}>{c.label}</option>)}
            </select>
          </Field>
          <button className="primary">Add source</button>
        </form>
      </section>

      <section className="card" aria-labelledby="rep-h">
        <h2 id="rep-h">Reports</h2>
        {reports.length === 0 ? <p className="muted">Nothing to review.</p> : (
          <div className="stack">
            {reports.map((r) => (
              <div key={r.id} className="card">
                <div className="meta"><span className="pill">{r.target_type}</span><span>{r.reason}</span><Time iso={r.created_at} /></div>
                {r.preview && <p className="prose">{String(r.preview.title ?? r.preview.body ?? r.preview.username ?? "")}</p>}
                {r.details && <p className="muted small">“{r.details}”</p>}
                <div className="row">
                  <button onClick={() => run(() => api(`/admin/reports/${r.id}/resolve?action=dismiss`, { method: "POST" }), "Dismissed.")}>Keep it</button>
                  <button className="danger" onClick={() => run(() => api(`/admin/reports/${r.id}/resolve?action=remove`, { method: "POST" }), "Removed.")}>Take it down</button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="card" aria-labelledby="fb-h">
        <h2 id="fb-h">Feedback</h2>
        {feedback.length === 0 ? <p className="muted">No feedback yet.</p> : feedback.map((f) => (
          <div key={f.id} style={{ padding: "8px 0" }}>
            <p className="prose" style={{ margin: 0 }}>{f.message}</p>
            <p className="muted small">{f.contact ?? "No contact given"} · <Time iso={f.created_at} /></p>
          </div>
        ))}
      </section>
    </div>
  );
}
