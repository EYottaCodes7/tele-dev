"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Compass, Handshake, ShieldCheck, Sparkles } from "lucide-react";
import { api, type FeedItem, type Meta } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { FeedCard } from "@/components/cards";
import { Chips, Empty, ErrorNote, Loading, useDebounced } from "@/components/ui";

const VALUE = [
  { Icon: Compass, title: "Discover", text: "Jobs, internships, hackathons and events from Telegram, sorted and searchable. Every post links back to its source." },
  { Icon: Sparkles, title: "Show real work", text: "Profiles built on projects and contributions, not just a list of skills." },
  { Icon: Handshake, title: "Find people", text: "Post what you're building or learning. Find a teammate, a study partner or a mentor." },
  { Icon: ShieldCheck, title: "Stay in control", text: "You choose what's public. Preview your page as anyone else sees it." },
];

function Hero() {
  return (
    <section className="hero" aria-labelledby="hero-h">
      <h1 id="hero-h">
        Find the jobs and people{" "}
        <span className="accent">worth your time
          <svg viewBox="0 0 100 12" preserveAspectRatio="none" aria-hidden="true"><path d="M1 8 C 25 2, 60 2, 99 7" pathLength={100} /></svg>
        </span>
      </h1>
      <p className="lead">The best of Ethiopia&apos;s Telegram developer communities, in one searchable place. Show what you&apos;ve built, not just what you claim.</p>
      <div className="row">
        <Link href="/register" className="btn primary big">Join Tele Dev</Link>
        <a href="#feed" className="btn big">Browse the feed</a>
      </div>
      <small>Free to join. Takes a minute.</small>
    </section>
  );
}

export default function FeedPage() {
  const { ready, me } = useAuth();
  const [meta, setMeta] = useState<Meta | null>(null);
  const [category, setCategory] = useState("");
  const [q, setQ] = useState("");
  const dq = useDebounced(q);
  const [items, setItems] = useState<FeedItem[]>([]);
  const [next, setNext] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => { api<Meta>("/meta").then(setMeta).catch(() => {}); }, []);

  const load = useCallback(async (page: number, replace: boolean) => {
    setLoading(true);
    setError(null);
    const p = new URLSearchParams({ page: String(page), limit: "15" });
    if (category) p.set("category", category);
    if (dq.trim()) p.set("q", dq.trim());
    try {
      const r = await api<{ items: FeedItem[]; next_page: number | null }>(`/feed?${p}`);
      setItems((prev) => (replace ? r.items : [...prev, ...r.items]));
      setNext(r.next_page);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, [category, dq]);

  // reload when filters (or sign-in state, which changes the "saved" flags) change
  useEffect(() => { if (ready) load(1, true); }, [load, ready, me?.id]);

  const signedOut = ready && !me;
  return (
    <>
      {signedOut && <Hero />}
      {signedOut && (
        <div className="value-grid" aria-label="Why Tele Dev">
          {VALUE.map(({ Icon, title, text }, i) => (
            <div className="card enter" style={{ ["--i" as string]: i }} key={title}>
              <Icon className="icon" aria-hidden="true" />
              <h3>{title}</h3>
              <p>{text}</p>
            </div>
          ))}
        </div>
      )}
      <div className="grid two" id="feed">
        <section aria-labelledby="feed-h">
          <div className="page-head">
            <h1 id="feed-h" style={signedOut ? { fontSize: 22, fontWeight: 600 } : undefined}>{signedOut ? "Latest from the community" : "Discover"}</h1>
            <p>Newest first. Every post links to its source.</p>
          </div>
          <div className="field">
            <label htmlFor="q" className="sr-only">Search the feed</label>
            <input id="q" type="search" placeholder="Search jobs, topics… in Amharic or English" value={q} onChange={(e) => setQ(e.target.value)} />
          </div>
          <Chips
            label="Filter by category"
            value={category}
            onChange={setCategory}
            options={[{ key: "", label: "All" }, ...(meta?.categories ?? []).map((c) => ({ key: c.key, label: c.label, count: c.count }))]}
          />
          <ErrorNote error={error} />
          <div className="stack" style={{ marginTop: 16 }}>
            {items.map((i, n) => <FeedCard key={i.id} item={i} i={n} />)}
          </div>
          {loading && <Loading />}
          {!loading && !error && items.length === 0 && (
            <Empty title="Nothing here yet.">
              {q || category ? "Try a different search or category." : "New posts show up here as channels are synced."}
            </Empty>
          )}
          {next && !loading && <p style={{ textAlign: "center", marginTop: 16 }}><button onClick={() => load(next, false)}>Load more</button></p>}
        </section>
        <aside className="stack" aria-label="Quick links">
          <div className="card">
            <h3>Need a teammate?</h3>
            <p className="muted small">Post what you&apos;re building or learning, or help someone else.</p>
            <Link className="btn primary" href="/board">Open the board</Link>
          </div>
          <div className="card">
            <h3>Show what you know</h3>
            <p className="muted small">Projects, posts and contributions, not just a skills list.</p>
            <Link className="btn" href={me ? `/u/${me.username}` : "/register"}>{me ? "View my profile" : "Create a profile"}</Link>
          </div>
        </aside>
      </div>
    </>
  );
}
