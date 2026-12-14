"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { api, type Comment, type Post } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { POST_TYPE_LABEL, SaveButton } from "@/components/cards";
import { Avatar, ErrorNote, Loading, Time } from "@/components/ui";
import ReportButton from "@/components/ReportButton";

function CommentView({ c, reply, onChanged, onReply }: { c: Comment; reply?: boolean; onChanged: () => void; onReply: (id: number) => void }) {
  const { me } = useAuth();
  const [votes, setVotes] = useState({ n: c.upvotes, up: c.viewer.upvoted });
  const [err, setErr] = useState<string | null>(null);
  const vote = async () => {
    setErr(null);
    try {
      const r = await api<{ upvoted: boolean; upvotes: number }>(`/comments/${c.id}/upvote`, { method: "POST" });
      setVotes({ n: r.upvotes, up: r.upvoted });
    } catch (e) { setErr((e as Error).message); }
  };
  const remove = async () => {
    if (!confirm("Delete this comment?")) return;
    await api(`/comments/${c.id}`, { method: "DELETE" });
    onChanged();
  };
  return (
    <div className={`card comment${reply ? " reply" : ""}`}>
      <div className="row">
        <Avatar person={c.author} />
        <div>
          <Link href={`/u/${c.author.username}`}><b>{c.author.display_name}</b></Link>
          <span className="muted small"> @{c.author.username} · rep {c.author.reputation} · <Time iso={c.created_at} /></span>
        </div>
      </div>
      <p className="prose" style={{ margin: ".5rem 0" }}>{c.body}</p>
      <ErrorNote error={err} />
      {c.status === "visible" && (
        <div className="row">
          {me && !c.viewer.is_author && <button onClick={vote} aria-pressed={votes.up}>▲ {votes.n}</button>}
          {(!me || c.viewer.is_author) && <span className="muted small">▲ {votes.n}</span>}
          {me && <button className="ghost" onClick={() => onReply(c.id)}>Reply</button>}
          {c.viewer.is_author && <button className="ghost danger" onClick={remove}>Delete</button>}
          {!c.viewer.is_author && <ReportButton targetType="comment" targetId={c.id} />}
        </div>
      )}
    </div>
  );
}

export default function PostPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { me, ready } = useAuth();
  const [post, setPost] = useState<Post | null>(null);
  const [comments, setComments] = useState<Comment[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [body, setBody] = useState("");
  const [parent, setParent] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [votes, setVotes] = useState({ n: 0, up: false });

  const load = useCallback(async () => {
    try {
      const [p, c] = await Promise.all([api<Post>(`/posts/${id}`), api<{ comments: Comment[] }>(`/posts/${id}/comments`)]);
      setPost(p);
      setVotes({ n: p.upvotes, up: p.viewer.upvoted });
      setComments(c.comments);
    } catch (e) { setError((e as Error).message); }
  }, [id]);

  useEffect(() => { if (ready) load(); }, [load, ready, me?.id]);

  if (error) return (<><ErrorNote error={error} /><Link href="/community">← Community</Link></>);
  if (!post) return <Loading />;

  const isRequest = ["question", "collab_build", "collab_study", "offer_help"].includes(post.type);
  const act = async (fn: () => Promise<unknown>) => { setError(null); try { await fn(); await load(); } catch (e) { setError((e as Error).message); } };
  const vote = () => act(async () => {
    const r = await api<{ upvoted: boolean; upvotes: number }>(`/posts/${post.id}/upvote`, { method: "POST" });
    setVotes({ n: r.upvotes, up: r.upvoted });
  });
  const send = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    await act(() => api(`/posts/${post.id}/comments`, { method: "POST", body: { body, parent_id: parent } }));
    setBody(""); setParent(null); setBusy(false);
  };

  const top = comments.filter((c) => !c.parent_id);
  return (
    <div className="stack">
      <p><Link href={isRequest ? "/board" : "/community"}>← Back</Link></p>
      <article className="card">
        <div className="meta">
          <span className="pill">{POST_TYPE_LABEL[post.type]}</span>
          {post.status === "closed" && <span className="pill off">Fulfilled</span>}
          {post.status === "hidden" && <span className="pill warn">Under review — only you can see this</span>}
          <Time iso={post.created_at} />
          {post.updated_at && <span>(edited)</span>}
        </div>
        <h1 style={{ marginTop: ".4rem" }}>{post.title}</h1>
        <div className="prose">{post.body}</div>
        {post.tags.length > 0 && <div className="row" style={{ marginTop: ".75rem" }}>{post.tags.map((t) => <Link key={t} className="tag" href={`/board?tag=${t}`}>#{t}</Link>)}</div>}
        <hr className="divider" />
        <div className="row spread">
          <Link href={`/u/${post.author.username}`} className="row" style={{ color: "inherit" }}>
            <Avatar person={post.author} />
            <span><b>{post.author.display_name}</b><br /><span className="muted small">@{post.author.username} · rep {post.author.reputation}</span></span>
          </Link>
          <div className="row">
            {me && !post.viewer.is_author ? <button onClick={vote} aria-pressed={votes.up}>▲ {votes.n}</button> : <span className="muted">▲ {votes.n}</span>}
            <SaveButton type="post" id={post.id} initial={post.viewer.bookmarked} />
            {!post.viewer.is_author && <ReportButton targetType="post" targetId={post.id} />}
          </div>
        </div>
        {post.contact_telegram && (
          <p style={{ marginTop: ".75rem" }}>
            <a className="btn" href={post.contact_telegram} target="_blank" rel="noopener noreferrer">Contact on Telegram ↗</a>
            <span className="muted small"> The author chose to share this.</span>
          </p>
        )}
        {post.viewer.is_author && (
          <div className="row" style={{ marginTop: ".75rem" }}>
            {isRequest && post.status !== "hidden" && (
              <button onClick={() => act(() => api(`/posts/${post.id}/status?closed=${post.status === "open"}`, { method: "POST" }))}>
                {post.status === "open" ? "Mark as fulfilled" : "Reopen"}
              </button>
            )}
            <button className="danger" onClick={async () => { if (confirm("Delete this post?")) { await api(`/posts/${post.id}`, { method: "DELETE" }); router.push("/community"); } }}>Delete</button>
          </div>
        )}
      </article>

      <section aria-labelledby="c-h">
        <h2 id="c-h">{comments.length} {comments.length === 1 ? "response" : "responses"}</h2>
        {top.map((c) => (
          <div key={c.id}>
            <CommentView c={c} onChanged={load} onReply={setParent} />
            {comments.filter((r) => r.parent_id === c.id).map((r) => <CommentView key={r.id} c={r} reply onChanged={load} onReply={() => setParent(c.id)} />)}
          </div>
        ))}
        {me ? (
          post.status === "open" || !isRequest ? (
            <form onSubmit={send} className="card" style={{ marginTop: ".75rem" }}>
              {parent && <p className="muted small">Replying to a comment. <button type="button" className="ghost" onClick={() => setParent(null)}>Cancel</button></p>}
              <label htmlFor="cb">{isRequest ? "Respond to this request" : "Add a comment"}</label>
              <textarea id="cb" required maxLength={4000} value={body} onChange={(e) => setBody(e.target.value)} />
              <p style={{ marginTop: ".5rem" }}><button className="primary" disabled={busy || !body.trim()}>Post</button></p>
            </form>
          ) : <p className="muted">This request is closed.</p>
        ) : <p className="card"><Link href="/login">Sign in</Link> to respond.</p>}
      </section>
    </div>
  );
}
