"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { api, type Person } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Empty, ErrorNote, Loading, Time } from "@/components/ui";

type N = { id: number; kind: string; created_at: string; read: boolean; actor: Person | null; post: { id: number; title: string } | null };

const TEXT: Record<string, string> = {
  follow: "started following you",
  comment: "commented on your post",
  reply: "replied to your comment",
  upvote: "upvoted your contribution",
  collab_response: "responded to your request",
};

export default function NotificationsPage() {
  const { me, ready, refreshUnread } = useAuth();
  const router = useRouter();
  const [items, setItems] = useState<N[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try { setItems((await api<{ notifications: N[] }>("/notifications")).notifications); } catch (e) { setError((e as Error).message); }
  }, []);
  useEffect(() => { if (ready && !me) router.replace("/login"); else if (ready) load(); }, [ready, me, router, load]);

  const markAll = async () => { await api("/notifications/read", { method: "POST" }); await load(); refreshUnread(); };

  if (!items) return <><ErrorNote error={error} /><Loading /></>;
  const hasUnread = items.some((n) => !n.read);
  return (
    <div>
      <div className="row spread"><h1>Notifications</h1>{hasUnread && <button onClick={markAll}>Mark all as read</button>}</div>
      <ErrorNote error={error} />
      <div className="stack" style={{ marginTop: "1rem" }}>
        {items.map((n) => (
          <div key={n.id} className={`card${n.read ? "" : " unread"}`}>
            <div className="row spread">
              <span>
                {n.actor ? <Link href={`/u/${n.actor.username}`}><b>{n.actor.display_name}</b></Link> : "Someone"} {TEXT[n.kind] ?? n.kind}
                {n.post && <> — <Link href={`/posts/${n.post.id}`}>{n.post.title}</Link></>}
              </span>
              <span className="muted small"><Time iso={n.created_at} /></span>
            </div>
          </div>
        ))}
      </div>
      {items.length === 0 && <Empty title="You're all caught up">New followers, replies and upvotes will show up here.</Empty>}
    </div>
  );
}
