"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { api, type FeedItem, type Post } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { FeedCard, PostCard } from "@/components/cards";
import { Empty, ErrorNote, Loading } from "@/components/ui";

type Row =
  | { type: "item"; saved_at: string; item: FeedItem & { unavailable?: boolean } }
  | { type: "post"; saved_at: string; post: Post };

export default function SavedPage() {
  const { me, ready } = useAuth();
  const router = useRouter();
  const [rows, setRows] = useState<Row[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try { setRows((await api<{ bookmarks: Row[] }>("/bookmarks")).bookmarks); } catch (e) { setError((e as Error).message); }
  }, []);
  useEffect(() => { if (ready && !me) router.replace("/login"); else if (ready) load(); }, [ready, me, router, load]);

  if (!rows) return <><ErrorNote error={error} /><Loading /></>;
  const remove = async (type: string, id: number) => { await api(`/bookmarks/${type}/${id}`, { method: "DELETE" }); load(); };
  return (
    <div>
      <h1>Saved</h1>
      <p className="muted">Your read-later list. Only you can see it.</p>
      <ErrorNote error={error} />
      <div className="stack" style={{ marginTop: "1rem" }}>
        {rows.map((r) =>
          r.type === "post" ? (
            <div key={`p${r.post.id}`}><PostCard post={r.post} /></div>
          ) : r.item.unavailable ? (
            <div key={`i${r.item.id}`} className="card">
              <span className="pill warn">No longer available</span>
              <h3 style={{ marginTop: ".4rem" }}>{r.item.title}</h3>
              <p className="muted small">This post was removed at its source. {r.item.original_url && <a href={r.item.original_url} target="_blank" rel="noopener noreferrer">Try the original link</a>}</p>
              <button onClick={() => remove("item", r.item.id)}>Remove from saved</button>
            </div>
          ) : (
            <div key={`i${r.item.id}`}><FeedCard item={r.item} /></div>
          ),
        )}
      </div>
      {rows.length === 0 && <Empty title="Nothing saved yet">Tap Save on anything in the <Link href="/">feed</Link> or <Link href="/board">board</Link> to read it later.</Empty>}
    </div>
  );
}
