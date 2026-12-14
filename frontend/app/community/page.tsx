"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api, type Post } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { PostCard } from "@/components/cards";
import { Chips, Empty, ErrorNote, Loading, useDebounced } from "@/components/ui";

export default function CommunityPage() {
  const { ready, me } = useAuth();
  const [scope, setScope] = useState<"all" | "following">("all");
  const [type, setType] = useState("");
  const [q, setQ] = useState("");
  const dq = useDebounced(q);
  const [posts, setPosts] = useState<Post[]>([]);
  const [next, setNext] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async (page: number, replace: boolean) => {
    setLoading(true);
    setError(null);
    const p = new URLSearchParams({ page: String(page) });
    if (type) p.set("type", type);
    if (dq.trim()) p.set("q", dq.trim());
    if (scope === "following") p.set("following", "true");
    try {
      const r = await api<{ posts: Post[]; next_page: number | null }>(`/posts?${p}`);
      setPosts((prev) => (replace ? r.posts : [...prev, ...r.posts]));
      setNext(r.next_page);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, [type, dq, scope]);

  useEffect(() => { if (ready) load(1, true); }, [load, ready, me?.id]);

  return (
    <div>
      <div className="row spread">
        <div><h1>Community</h1><p className="muted">Discussions, questions and requests from developers.</p></div>
        <Link className="btn primary" href={me ? "/posts/new" : "/login"}>New post</Link>
      </div>
      <div className="grid" style={{ marginTop: ".75rem" }}>
        {me && (
          <Chips label="Whose posts" value={scope} onChange={(v) => setScope((v || "all") as "all" | "following")}
            options={[{ key: "all", label: "Everyone" }, { key: "following", label: "People I follow" }]} />
        )}
        <Chips label="Post type" value={type} onChange={setType} options={[
          { key: "", label: "All types" }, { key: "discussion", label: "Discussions" }, { key: "question", label: "Questions" },
          { key: "collab_build", label: "Build together" }, { key: "collab_study", label: "Study partner" }, { key: "offer_help", label: "Offering help" },
        ]} />
        <div>
          <label className="sr-only" htmlFor="cq">Search posts</label>
          <input id="cq" type="search" placeholder="Search posts…" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
      </div>
      <ErrorNote error={error} />
      <div className="stack" style={{ marginTop: "1rem" }}>{posts.map((p, n) => <PostCard key={p.id} post={p} i={n} />)}</div>
      {loading && <Loading />}
      {!loading && !error && posts.length === 0 && (
        <Empty title={scope === "following" ? "No posts from people you follow yet" : "No posts yet"}>
          {scope === "following" ? <>Find people on the <Link href="/people">People</Link> page.</> : "Start the conversation."}
        </Empty>
      )}
      {next && !loading && <p style={{ textAlign: "center", marginTop: "1rem" }}><button onClick={() => load(next, false)}>Load more</button></p>}
    </div>
  );
}
