"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Avatar, ErrorNote, Loading, Time } from "@/components/ui";
import ReportButton from "@/components/ReportButton";

type Profile = {
  visible: boolean;
  reason?: string;
  audience?: "owner" | "member" | "public";
  id: number;
  username: string;
  display_name: string;
  headline: string | null;
  bio: string | null;
  location: string | null;
  avatar_url: string | null;
  banner_url: string | null;
  years_experience: number | null;
  joined_at: string;
  skills: string[];
  interests: string[];
  links: { id: number; kind: string; url: string }[];
  projects: { id: number; title: string; description: string | null; url: string | null; repo_url: string | null }[];
  experience?: { id: number; title: string; company: string | null; start_year: number | null; end_year: number | null; description: string | null }[];
  right_now?: { learning: string | null; building: string | null; seeking: string | null; open_to_help: boolean };
  stats: { xp: number; level: number; xp_to_next_level: number; reputation: number; streak_days: number };
  badges: { key: string; name: string; description: string }[];
  followers: number;
  following: number;
  has_resume_file: boolean;
  activity?: {
    posts: { id: number; title: string; type: string; created_at: string }[];
    comments: { id: number; post_id: number; post_title: string; body: string; created_at: string }[];
  };
  viewer?: { is_following: boolean; is_blocked: boolean };
};

type Preview = "" | "member" | "public";

export default function ProfilePage() {
  const { username } = useParams<{ username: string }>();
  const { me, ready } = useAuth();
  const [p, setP] = useState<Profile | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notFound, setNotFound] = useState(false);
  const [preview, setPreview] = useState<Preview>("");
  const [copied, setCopied] = useState(false);

  const isOwner = !!me && me.username === username;

  const load = useCallback(async () => {
    setError(null);
    try {
      setP(await api<Profile>(`/users/${username}${preview ? `?preview=${preview}` : ""}`));
      setNotFound(false);
    } catch (e) {
      if (e instanceof ApiError && e.status === 404) setNotFound(true);
      else setError((e as Error).message);
    }
  }, [username, preview]);

  useEffect(() => { if (ready) load(); }, [load, ready, me?.id]);

  if (notFound) return <div className="card empty"><h1>Profile not found</h1><p>It may not exist, or it isn't visible to you.</p><Link href="/people">Browse people</Link></div>;
  if (!p) return <><ErrorNote error={error} /><Loading /></>;

  const follow = async () => {
    try {
      await api(`/users/${username}/follow`, { method: p.viewer?.is_following ? "DELETE" : "POST" });
      await load();
    } catch (e) { setError((e as Error).message); }
  };
  const block = async () => {
    if (!confirm(`Block @${username}? You won't see each other's content and any follows are removed.`)) return;
    await api(`/users/${username}/block`, { method: "POST" });
    window.location.href = "/people";
  };
  const copyLink = async () => {
    try { await navigator.clipboard.writeText(`${window.location.origin}/u/${username}`); setCopied(true); setTimeout(() => setCopied(false), 2000); } catch { /* clipboard blocked */ }
  };
  const downloadResume = async () => {
    // The resume needs the auth header, so fetch it and open the blob rather than a plain link.
    const res = await fetch(`/api/users/${username}/resume`, { credentials: "same-origin" });
    if (!res.ok) return setError("Resume isn't available.");
    window.open(URL.createObjectURL(await res.blob()), "_blank", "noopener");
  };

  const PreviewBar = isOwner && (
    <div className="preview-bar" role="group" aria-label="View your profile as">
      <b>{preview ? "Previewing how others see you" : "This is your profile"}</b>
      {([["", "As me"], ["member", "As a signed-in member"], ["public", "As a visitor"]] as [Preview, string][]).map(([k, l]) => (
        <button key={k} aria-pressed={preview === k} onClick={() => setPreview(k)}>{l}</button>
      ))}
      <Link className="btn" href="/settings">Edit profile & privacy</Link>
    </div>
  );

  if (!p.visible) return (
    <>
      {PreviewBar}
      <div className="card empty"><h1>@{p.username}</h1><p>{p.reason}</p><p className="muted small">That's what this audience sees: nothing from your profile.</p></div>
    </>
  );

  return (
    <div className="stack">
      {PreviewBar}
      <ErrorNote error={error} />
      <section className="card" style={{ padding: 0, overflow: "hidden" }}>
        <div className="banner" style={p.banner_url ? { backgroundImage: `url(${p.banner_url})` } : undefined} />
        <div style={{ padding: "0 1rem 1rem" }}>
          <div className="row spread" style={{ marginTop: -42, alignItems: "flex-end" }}>
            <Avatar person={p} large />
            <div className="row">
              {isOwner && !preview && <Link className="btn" href="/settings">Edit profile</Link>}
              {!isOwner && me && <button className={p.viewer?.is_following ? "" : "primary"} onClick={follow}>{p.viewer?.is_following ? "Following ✓" : "Follow"}</button>}
              {!isOwner && !me && <Link className="btn primary" href="/login">Sign in to follow</Link>}
              <button onClick={copyLink}>{copied ? "Link copied" : "Copy profile link"}</button>
            </div>
          </div>
          <h1 style={{ marginTop: ".5rem" }}>{p.display_name}</h1>
          <div className="muted">@{p.username}{p.location && ` · ${p.location}`}{p.years_experience != null && ` · ${p.years_experience} yrs experience`}</div>
          {p.headline && <p style={{ marginTop: ".4rem", fontWeight: 600 }}>{p.headline}</p>}
          {p.bio && <p className="prose">{p.bio}</p>}
          <div className="row" style={{ marginTop: ".5rem" }}>
            <div className="stat"><b>{p.followers}</b><span className="muted small">followers</span></div>
            <div className="stat"><b>{p.following}</b><span className="muted small">following</span></div>
            <div className="stat"><b>{p.stats.reputation}</b><span className="muted small">reputation</span></div>
            <div className="stat"><b>L{p.stats.level} · {p.stats.xp}</b><span className="muted small">XP</span></div>
            {p.stats.streak_days > 0 && <div className="stat"><b>{p.stats.streak_days}d</b><span className="muted small">contribution streak</span></div>}
            <Link href="/rules" className="small">How is this calculated?</Link>
          </div>
        </div>
      </section>

      {p.right_now && (p.right_now.learning || p.right_now.building || p.right_now.seeking || p.right_now.open_to_help) && (
        <section className="card" aria-labelledby="now-h">
          <h2 id="now-h" style={{ marginTop: 0 }}>Right now</h2>
          <dl style={{ margin: 0 }}>
            {p.right_now.building && <><dt className="muted small">Building</dt><dd style={{ margin: "0 0 .5rem" }}>{p.right_now.building}</dd></>}
            {p.right_now.learning && <><dt className="muted small">Learning</dt><dd style={{ margin: "0 0 .5rem" }}>{p.right_now.learning}</dd></>}
            {p.right_now.seeking && <><dt className="muted small">Looking for</dt><dd style={{ margin: "0 0 .5rem" }}>{p.right_now.seeking}</dd></>}
          </dl>
          {p.right_now.open_to_help && <span className="pill">Open to help</span>}
        </section>
      )}

      <section className="card" aria-labelledby="sk-h">
        <h2 id="sk-h" style={{ marginTop: 0 }}>Skills & interests</h2>
        {p.skills.length === 0 && p.interests.length === 0 && <p className="muted">Nothing listed yet.</p>}
        <div className="row">{p.skills.map((s) => <span className="pill" key={s}>{s}</span>)}</div>
        {p.interests.length > 0 && <><p className="muted small" style={{ margin: ".75rem 0 .25rem" }}>Interested in</p><div className="row">{p.interests.map((s) => <span className="tag" key={s}>{s}</span>)}</div></>}
        <p className="muted small" style={{ marginTop: ".75rem" }}>Skills are self-reported. Look at projects and activity below for evidence.</p>
      </section>

      <section className="card" aria-labelledby="pr-h">
        <h2 id="pr-h" style={{ marginTop: 0 }}>Projects</h2>
        {p.projects.length === 0 && <p className="muted">No projects added yet.</p>}
        {p.projects.map((x) => (
          <div key={x.id} style={{ marginBottom: ".75rem" }}>
            <b>{x.title}</b>
            {x.description && <p className="muted" style={{ margin: ".15rem 0" }}>{x.description}</p>}
            <div className="row small">
              {x.url && <a href={x.url} target="_blank" rel="noopener noreferrer">Live ↗</a>}
              {x.repo_url && <a href={x.repo_url} target="_blank" rel="noopener noreferrer">Code ↗</a>}
            </div>
          </div>
        ))}
      </section>

      {p.experience && p.experience.length > 0 && (
        <section className="card" aria-labelledby="ex-h">
          <h2 id="ex-h" style={{ marginTop: 0 }}>Experience</h2>
          {p.experience.map((e) => (
            <div key={e.id} style={{ marginBottom: ".75rem" }}>
              <b>{e.title}</b>{e.company && <> · {e.company}</>}
              <div className="muted small">{e.start_year ?? "?"} – {e.end_year ?? "present"}</div>
              {e.description && <p style={{ margin: ".15rem 0" }}>{e.description}</p>}
            </div>
          ))}
        </section>
      )}

      {p.badges.length > 0 && (
        <section className="card" aria-labelledby="bd-h">
          <h2 id="bd-h" style={{ marginTop: 0 }}>Badges</h2>
          <div className="row">{p.badges.map((b) => <span key={b.key} className="pill" title={b.description}>🏅 {b.name}</span>)}</div>
        </section>
      )}

      {p.activity && (
        <section className="card" aria-labelledby="ac-h">
          <h2 id="ac-h" style={{ marginTop: 0 }}>Recent contributions</h2>
          {p.activity.posts.length === 0 && p.activity.comments.length === 0 && <p className="muted">No public activity yet.</p>}
          {p.activity.posts.map((x) => <p key={`p${x.id}`} style={{ margin: ".25rem 0" }}>📝 <Link href={`/posts/${x.id}`}>{x.title}</Link> <span className="muted small"><Time iso={x.created_at} /></span></p>)}
          {p.activity.comments.map((x) => <p key={`c${x.id}`} style={{ margin: ".25rem 0" }}>💬 on <Link href={`/posts/${x.post_id}`}>{x.post_title}</Link>: <span className="muted">{x.body}</span></p>)}
        </section>
      )}

      <section className="card" aria-labelledby="ln-h">
        <h2 id="ln-h" style={{ marginTop: 0 }}>Links</h2>
        <div className="row">
          {p.links.map((l) => <a key={l.id} className="btn" href={l.url} target="_blank" rel="noopener noreferrer">{l.kind} ↗</a>)}
          {p.has_resume_file && <button onClick={downloadResume}>Download CV (PDF)</button>}
          {p.links.length === 0 && !p.has_resume_file && <span className="muted">No links yet.</span>}
        </div>
      </section>

      {!isOwner && me && (
        <div className="row">
          <ReportButton targetType="user" targetId={p.id} />
          <button className="ghost danger" onClick={block}>Block @{p.username}</button>
        </div>
      )}
    </div>
  );
}
