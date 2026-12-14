"use client";

import Link from "next/link";
import { useState, type CSSProperties } from "react";
import { ArrowUp, Bookmark, BookmarkCheck, ExternalLink, MessageSquare } from "lucide-react";
import { api, type FeedItem, type Post } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Avatar, Time } from "./ui";

export const POST_TYPE_LABEL: Record<string, string> = {
  discussion: "Discussion",
  question: "Question",
  collab_build: "Build together",
  collab_study: "Study partner",
  offer_help: "Offering help",
};

// Entrance: each card arrives 50ms after the previous one (capped so long lists don't feel slow).
const stagger = (i = 0): CSSProperties => ({ ["--i" as string]: Math.min(i, 8) });

export function SaveButton({ type, id, initial }: { type: "item" | "post"; id: number; initial: boolean }) {
  const { me } = useAuth();
  const [saved, setSaved] = useState(initial);
  const [busy, setBusy] = useState(false);
  if (!me) return <Link className="btn" href="/login"><Bookmark className="icon" />Save</Link>;
  const toggle = async () => {
    setBusy(true);
    try {
      if (saved) await api(`/bookmarks/${type}/${id}`, { method: "DELETE" });
      else await api("/bookmarks", { method: "POST", body: { target_type: type, target_id: id } });
      setSaved(!saved);
    } finally {
      setBusy(false);
    }
  };
  return (
    <button onClick={toggle} disabled={busy} aria-pressed={saved}>
      {saved ? <BookmarkCheck className="icon" /> : <Bookmark className="icon" />}
      {saved ? "Saved" : "Save"}
    </button>
  );
}

export function FeedCard({ item, i = 0 }: { item: FeedItem; i?: number }) {
  return (
    <article className="card hoverable enter" style={stagger(i)}>
      <div className="meta">
        <span className="pill">{item.category_label}</span>
        <span>
          via {item.source.url ? <a href={item.source.url} target="_blank" rel="noopener noreferrer">{item.source.title}</a> : item.source.title}
        </span>
        <span aria-hidden="true">·</span>
        <Time iso={item.published_at} />
        {item.edited_at && <span className="pill off">edited</span>}
      </div>
      <h3 style={{ marginTop: 8 }}><Link href={`/feed/${item.id}`}>{item.title}</Link></h3>
      <p className="muted prose" style={{ margin: "4px 0 16px" }}>{item.excerpt}</p>
      <div className="row">
        <Link className="btn" href={`/feed/${item.id}`}>Read</Link>
        {item.original_url && (
          <a className="btn" href={item.original_url} target="_blank" rel="noopener noreferrer">Original<ExternalLink className="icon" aria-hidden="true" /><span className="sr-only"> (opens Telegram)</span></a>
        )}
        <SaveButton type="item" id={item.id} initial={item.bookmarked} />
      </div>
    </article>
  );
}

export function PostCard({ post, i = 0 }: { post: Post; i?: number }) {
  return (
    <article className="card hoverable enter" style={stagger(i)}>
      <div className="meta">
        <span className="pill">{POST_TYPE_LABEL[post.type] ?? post.type}</span>
        {post.status === "closed" && <span className="pill off">Fulfilled</span>}
        <Time iso={post.created_at} />
      </div>
      <h3 style={{ marginTop: 8 }}><Link href={`/posts/${post.id}`}>{post.title}</Link></h3>
      <p className="muted prose" style={{ margin: "4px 0 8px" }}>{post.body}</p>
      {post.tags.length > 0 && (
        <div className="row" style={{ marginBottom: 12 }}>
          {post.tags.map((t) => <span className="tag" key={t}>#{t}</span>)}
        </div>
      )}
      <div className="row spread">
        <Link href={`/u/${post.author.username}`} className="row" style={{ color: "inherit" }}>
          <Avatar person={post.author} />
          <span>
            <b>{post.author.display_name}</b>
            <span className="muted small"> @{post.author.username} · rep {post.author.reputation}</span>
          </span>
        </Link>
        <span className="meta">
          <span className="row" style={{ gap: 4 }} aria-label={`${post.upvotes} upvotes`}><ArrowUp className="icon" aria-hidden="true" />{post.upvotes}</span>
          <span className="row" style={{ gap: 4 }} aria-label={`${post.comments} comments`}><MessageSquare className="icon" aria-hidden="true" />{post.comments}</span>
        </span>
      </div>
    </article>
  );
}
