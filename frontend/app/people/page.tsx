"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api, type Person } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Avatar, Empty, ErrorNote, Loading, useDebounced } from "@/components/ui";

export default function PeoplePage() {
  const { ready, me } = useAuth();
  const [q, setQ] = useState("");
  const [skill, setSkill] = useState("");
  const [helpers, setHelpers] = useState(false);
  const dq = useDebounced(q);
  const ds = useDebounced(skill);
  const [people, setPeople] = useState<Person[]>([]);
  const [next, setNext] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async (page: number, replace: boolean) => {
    setLoading(true);
    setError(null);
    const p = new URLSearchParams({ page: String(page) });
    if (dq.trim()) p.set("q", dq.trim());
    if (ds.trim()) p.set("skill", ds.trim());
    if (helpers) p.set("open_to_help", "true");
    try {
      const r = await api<{ users: Person[]; next_page: number | null }>(`/users?${p}`);
      setPeople((prev) => (replace ? r.users : [...prev, ...r.users]));
      setNext(r.next_page);
    } catch (e) { setError((e as Error).message); } finally { setLoading(false); }
  }, [dq, ds, helpers]);

  useEffect(() => { if (ready) load(1, true); }, [load, ready, me?.id]);

  return (
    <div>
      <h1>People</h1>
      <p className="muted">Developers who chose to be discoverable. Only profiles you're allowed to see are listed.</p>
      <div className="row" style={{ margin: ".75rem 0" }}>
        <div style={{ flex: "1 1 220px" }}><label className="sr-only" htmlFor="pq">Search people</label><input id="pq" type="search" placeholder="Search by name or headline…" value={q} onChange={(e) => setQ(e.target.value)} /></div>
        <div style={{ flex: "0 1 180px" }}><label className="sr-only" htmlFor="ps">Skill</label><input id="ps" placeholder="Skill, e.g. python" value={skill} onChange={(e) => setSkill(e.target.value)} /></div>
        <label style={{ margin: 0 }}><input type="checkbox" checked={helpers} onChange={(e) => setHelpers(e.target.checked)} />Open to help</label>
      </div>
      <ErrorNote error={error} />
      <div className="grid" style={{ gridTemplateColumns: "repeat(auto-fill, minmax(280px, 1fr))" }}>
        {people.map((p) => (
          <Link key={p.username} href={`/u/${p.username}`} className="card" style={{ color: "inherit", textDecoration: "none" }}>
            <div className="row">
              <Avatar person={p} />
              <div>
                <b>{p.display_name}</b>
                <div className="muted small">@{p.username} · rep {p.reputation}</div>
              </div>
            </div>
            {p.headline && <p style={{ margin: ".5rem 0 .25rem" }}>{p.headline}</p>}
            <div className="row">
              {p.open_to_help && <span className="pill">Open to help</span>}
              {(p.skills ?? []).map((s) => <span className="tag" key={s}>{s}</span>)}
            </div>
          </Link>
        ))}
      </div>
      {loading && <Loading />}
      {!loading && !error && people.length === 0 && <Empty title="No one matches">Try a different skill or clear the filters.</Empty>}
      {next && !loading && <p style={{ textAlign: "center", marginTop: "1rem" }}><button onClick={() => load(next, false)}>Load more</button></p>}
    </div>
  );
}
