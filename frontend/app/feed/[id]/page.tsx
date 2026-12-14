"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { api, type FeedItem } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { SaveButton } from "@/components/cards";
import { ErrorNote, Loading, Time } from "@/components/ui";
import ReportButton from "@/components/ReportButton";

export default function ItemPage() {
  const { id } = useParams<{ id: string }>();
  const { ready, me } = useAuth();
  const [item, setItem] = useState<FeedItem | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!ready) return;
    api<FeedItem>(`/feed/${id}`).then(setItem).catch((e) => setError(e.message));
  }, [id, ready, me?.id]);

  if (error) return (<><ErrorNote error={error} /><Link href="/">← Back to the feed</Link></>);
  if (!item) return <Loading />;
  return (
    <article className="card">
      <p><Link href="/">← Back to the feed</Link></p>
      <div className="meta">
        <span className="pill">{item.category_label}</span>
        <span>via {item.source.url ? <a href={item.source.url} target="_blank" rel="noopener noreferrer">{item.source.title}</a> : item.source.title}</span>
        <span>·</span><Time iso={item.published_at} />
        {item.edited_at && <span className="pill off">edited at the source</span>}
      </div>
      <h1 style={{ marginTop: ".5rem" }}>{item.title}</h1>
      <div className="prose" lang="und">{item.text}</div>
      {item.has_media && <p className="muted small">This post also had an image or file. Open the original to see it.</p>}
      <hr className="divider" />
      <div className="row">
        {item.original_url
          ? <a className="btn primary" href={item.original_url} target="_blank" rel="noopener noreferrer">Open original on Telegram ↗</a>
          : <span className="muted small">No public link is available for this post.</span>}
        <SaveButton type="item" id={item.id} initial={item.bookmarked} />
        <ReportButton targetType="item" targetId={item.id} />
      </div>
      <p className="muted small" style={{ marginTop: ".75rem" }}>
        Text is shown as originally posted by {item.source.title}. Category is assigned automatically and can be wrong.
      </p>
    </article>
  );
}
