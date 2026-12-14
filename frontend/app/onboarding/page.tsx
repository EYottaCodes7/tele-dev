"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { ErrorNote, Loading } from "@/components/ui";

const SUGGESTED = ["Python", "JavaScript", "TypeScript", "React", "Next.js", "Node.js", "FastAPI", "Django", "Flutter", "Kotlin",
  "Swift", "Go", "Rust", "PostgreSQL", "Docker", "AWS", "Machine learning", "NLP", "Data analysis", "UI/UX", "DevOps", "Cybersecurity"];

function Picker({ title, hint, value, onChange }: { title: string; hint: string; value: string[]; onChange: (v: string[]) => void }) {
  const [custom, setCustom] = useState("");
  const toggle = (s: string) => onChange(value.includes(s) ? value.filter((x) => x !== s) : [...value, s]);
  const add = () => {
    const s = custom.trim();
    if (s && !value.some((x) => x.toLowerCase() === s.toLowerCase())) onChange([...value, s]);
    setCustom("");
  };
  const all = [...SUGGESTED, ...value.filter((v) => !SUGGESTED.includes(v))];
  return (
    <fieldset className="card" style={{ border: "1px solid var(--border)" }}>
      <legend><b>{title}</b></legend>
      <p className="muted small">{hint}</p>
      <div className="row">
        {all.map((s) => <button type="button" key={s} className="chip" aria-pressed={value.includes(s)} onClick={() => toggle(s)}>{s}</button>)}
      </div>
      <div className="row" style={{ marginTop: ".75rem" }}>
        <label className="sr-only" htmlFor={`c-${title}`}>Add your own</label>
        <input id={`c-${title}`} style={{ maxWidth: 260 }} placeholder="Add your own…" value={custom} maxLength={48}
          onChange={(e) => setCustom(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); add(); } }} />
        <button type="button" onClick={add}>Add</button>
      </div>
    </fieldset>
  );
}

export default function Onboarding() {
  const { me, ready, refreshMe } = useAuth();
  const router = useRouter();
  const [skills, setSkills] = useState<string[]>([]);
  const [interests, setInterests] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => { if (ready && !me) router.replace("/login"); }, [ready, me, router]);
  if (!me) return <Loading />;

  const finish = async (skip: boolean) => {
    setBusy(true);
    setError(null);
    try {
      if (!skip) await api("/me/skills", { method: "PUT", body: { skills, interests } });
      await api("/me/profile", { method: "PATCH", body: { onboarded: true } });
      await refreshMe();
      router.push(skip ? "/" : `/u/${me.username}`);
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  };

  return (
    <div className="stack">
      <h1>Welcome, @{me.username}</h1>
      <p className="muted">Tell us what you work with. You can change all of this later, and you control what's public.</p>
      <ErrorNote error={error} />
      <Picker title="Skills & technologies" hint="What you can do today." value={skills} onChange={setSkills} />
      <Picker title="Topics you want to follow" hint="What you're curious about or learning." value={interests} onChange={setInterests} />
      <p className="muted small">Skills you list are self-reported. Your profile shows evidence — projects, posts, contributions — next to them.</p>
      <div className="row">
        <button className="primary" disabled={busy} onClick={() => finish(false)}>Save and view my profile</button>
        <button disabled={busy} onClick={() => finish(true)}>Skip for now</button>
      </div>
    </div>
  );
}
