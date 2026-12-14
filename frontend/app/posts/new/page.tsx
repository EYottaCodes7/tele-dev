"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, type Post } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { ErrorNote, Field, Loading } from "@/components/ui";

const TYPES: { key: string; label: string; hint: string }[] = [
  { key: "collab_build", label: "Looking for someone to build with", hint: "A project, a startup idea, a hackathon team." },
  { key: "collab_study", label: "Looking for a study / learning partner", hint: "Learn something together and keep each other going." },
  { key: "question", label: "I need help with something", hint: "Ask a specific question." },
  { key: "offer_help", label: "I can help", hint: "Offer mentoring or review in an area you know." },
  { key: "discussion", label: "Start a discussion", hint: "Share something or ask for opinions." },
];

export default function NewPost() {
  const { me, ready } = useAuth();
  const router = useRouter();
  const [type, setType] = useState("discussion");
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [tags, setTags] = useState("");
  const [tz, setTz] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const t = new URLSearchParams(window.location.search).get("type");
    if (t && TYPES.some((x) => x.key === t)) setType(t);
  }, []);
  useEffect(() => { if (ready && !me) router.replace("/login"); }, [ready, me, router]);
  if (!me) return <Loading />;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const p = await api<Post>("/posts", {
        method: "POST",
        body: {
          type, title, body,
          tags: tags.split(",").map((t) => t.trim()).filter(Boolean),
          timezone_hint: tz.trim() || null,
        },
      });
      router.push(`/posts/${p.id}`);
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  };

  const isRequest = type !== "discussion";
  return (
    <form onSubmit={submit} className="card" style={{ maxWidth: 720, margin: "0 auto" }}>
      <h1>New post</h1>
      <ErrorNote error={error} />
      <fieldset style={{ border: 0, padding: 0, margin: "0 0 1rem" }}>
        <legend style={{ fontWeight: 600, marginBottom: ".4rem" }}>What are you looking for?</legend>
        {TYPES.map((t) => (
          <label key={t.key} style={{ display: "flex", gap: ".6rem", padding: ".5rem", border: "1px solid var(--border)", borderRadius: 10, marginBottom: ".4rem", fontWeight: 500 }}>
            <input type="radio" name="type" value={t.key} checked={type === t.key} onChange={() => setType(t.key)} style={{ width: "auto", minHeight: 0, marginTop: ".3rem" }} />
            <span><b>{t.label}</b><br /><span className="muted small">{t.hint}</span></span>
          </label>
        ))}
      </fieldset>
      <Field id="title" label="Title" hint="5–160 characters. Be specific."><input id="title" required minLength={5} maxLength={160} value={title} onChange={(e) => setTitle(e.target.value)} /></Field>
      <Field id="body" label="Details" hint="What you're doing, what you need, what you can offer. Plain text."><textarea id="body" required minLength={10} maxLength={8000} value={body} onChange={(e) => setBody(e.target.value)} /></Field>
      <Field id="tags" label="Tags" hint="Comma-separated, up to 6. Example: react, fastapi, hackathon"><input id="tags" value={tags} onChange={(e) => setTags(e.target.value)} /></Field>
      {isRequest && <Field id="tz" label="Time zone (optional)" hint="Helps people know when you're free, e.g. UTC+3."><input id="tz" maxLength={40} value={tz} onChange={(e) => setTz(e.target.value)} /></Field>}
      <p className="muted small">You can close a request as fulfilled later. Posts are public; you can report or delete content any time.</p>
      <button className="primary" disabled={busy}>{busy ? "Publishing…" : "Publish"}</button>
    </form>
  );
}
