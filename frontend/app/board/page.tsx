"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api, type Post } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { PostCard } from "@/components/cards";
import { Chips, Empty, ErrorNote, Loading, useDebounced } from "@/components/ui";

const TYPES = [
  { key: "", label: "All requests" },
  { key: "collab_build", label: "Build together" },
  { key: "collab_study", label: "Study partner" },
  { key: "question", label: "Get help" },
  { key: "offer_help", label: "Offering help" },
];

export default function BoardPage() {
  const { ready, me } = useAuth();
  const [type, setType] = useState("");
  const [tag, setTag] = useState("");
  const [q, setQ] = useState("");
  const [status, setStatus] = useState<"open" | "all">("open");
  const dq = useDebounced(q);
  const dtag = useDebounced(tag);
  const [posts, setPosts] = useState<Post[]>([]);
  const [next, setNext] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async (page: number, replace: boolean) => {
    setLoading(true);
    setError(null);
    const p = new URLSearchParams({ page: String(page), status });
    if (type) p.set("type", type);
    if (dq.trim()) p.set("q", dq.trim());
    if (dtag.trim()) p.set("tag", dtag.trim().replace(/^#/, ""));
    try {
      const r = await api<{ posts: Post[]; next_page: number | null }>(`/board?${p}`);
      setPosts((prev) => (replace ? r.posts : [...prev, ...r.posts]));
      setNext(r.next_page);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, [type, dq, dtag, status]);

  useEffect(() => { if (ready) load(1, true); }, [load, ready, me?.id]);

  return (
    <div>
      <div className="row spread">
        <div>
          <h1>Collaboration board</h1>
          <p className="muted">Find someone to build with, study with, or get help from — or offer your own.</p>
        </div>
        <Link className="btn primary" href={me ? "/posts/new?type=collab_build" : "/login"}>Post a request</Link>
      </div>
      <div className="grid" style={{ marginTop: ".75rem" }}>
        <Chips label="Request type" value={type} onChange={setType} options={TYPES} />
        <div className="row">
          <div style={{ flex: "1 1 220px" }}>
            <label className="sr-only" htmlFor="bq">Search requests</label>
            <input id="bq" type="search" placeholder="Search requests…" value={q} onChange={(e) => setQ(e.target.value)} />
          </div>
          <div style={{ flex: "0 1 180px" }}>
            <label className="sr-only" htmlFor="btag">Filter by tag</label>
            <input id="btag" placeholder="Tag, e.g. react" value={tag} onChange={(e) => setTag(e.target.value)} />
          </div>
          <label style={{ margin: 0 }}>
            <input type="checkbox" checked={status === "open"} onChange={(e) => setStatus(e.target.checked ? "open" : "all")} />
            Open only
          </label>
        </div>
      </div>
      <ErrorNote error={error} />
      <div className="stack" style={{ marginTop: "1rem" }}>{posts.map((p, n) => <PostCard key={p.id} post={p} i={n} />)}</div>
      {loading && <Loading />}
      {!loading && !error && posts.length === 0 && (
        <Empty title="No requests match">Try removing a filter — or be the first to post one.</Empty>
      )}
      {next && !loading && <p style={{ textAlign: "center", marginTop: "1rem" }}><button onClick={() => load(next, false)}>Load more</button></p>}
    </div>
  );
}
