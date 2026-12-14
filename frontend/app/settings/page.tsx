"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { ErrorNote, Field, Info, Loading } from "@/components/ui";

type Prof = {
  display_name: string; headline: string | null; bio: string | null; location: string | null;
  avatar_url: string | null; banner_url: string | null; years_experience: number | null;
  skills: string[]; interests: string[];
  links: { id: number; kind: string; url: string }[];
  projects: { id: number; title: string; description: string | null; url: string | null; repo_url: string | null }[];
  experience?: { id: number; title: string; company: string | null; start_year: number | null; end_year: number | null }[];
  right_now?: { learning: string | null; building: string | null; seeking: string | null; open_to_help: boolean };
  has_resume_file: boolean;
  stats: { xp: number; level: number; reputation: number };
  settings: Settings; // present only on your own profile
};
type Settings = {
  visibility: "public" | "members" | "private"; show_right_now: boolean; show_experience: boolean;
  show_activity: boolean; allow_contact: boolean; resume_public: boolean;
};

const nz = (s: string) => (s.trim() === "" ? null : s.trim());

function useSave() {
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const run = async (fn: () => Promise<unknown>, ok = "Saved") => {
    setErr(null); setMsg(null);
    try { await fn(); setMsg(ok); setTimeout(() => setMsg(null), 2500); } catch (e) { setErr((e as Error).message); }
  };
  return { msg, err, run };
}

function Status({ s }: { s: ReturnType<typeof useSave> }) {
  return <>{s.err && <ErrorNote error={s.err} />}{s.msg && <Info>{s.msg}</Info>}</>;
}

function Basics({ p, reload }: { p: Prof; reload: () => void }) {
  const s = useSave();
  const [f, setF] = useState({
    display_name: p.display_name, headline: p.headline ?? "", bio: p.bio ?? "", location: p.location ?? "",
    avatar_url: p.avatar_url ?? "", banner_url: p.banner_url ?? "", years_experience: p.years_experience?.toString() ?? "",
    currently_building: p.right_now?.building ?? "", currently_learning: p.right_now?.learning ?? "", seeking: p.right_now?.seeking ?? "",
    open_to_help: p.right_now?.open_to_help ?? false,
  });
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setF({ ...f, [k]: e.target.value });
  const save = (e: React.FormEvent) => {
    e.preventDefault();
    s.run(async () => {
      await api("/me/profile", { method: "PATCH", body: {
        display_name: f.display_name, headline: nz(f.headline), bio: nz(f.bio), location: nz(f.location),
        avatar_url: nz(f.avatar_url), banner_url: nz(f.banner_url),
        years_experience: f.years_experience === "" ? null : Number(f.years_experience),
        currently_building: nz(f.currently_building), currently_learning: nz(f.currently_learning), seeking: nz(f.seeking),
        open_to_help: f.open_to_help,
      } });
      reload();
    });
  };
  return (
    <form className="card" onSubmit={save} aria-labelledby="basics-h">
      <h2 id="basics-h" style={{ marginTop: 0 }}>Profile</h2>
      <Status s={s} />
      <Field id="dn" label="Display name"><input id="dn" required maxLength={80} value={f.display_name} onChange={set("display_name")} /></Field>
      <Field id="hl" label="Headline" hint="One line, e.g. “Backend engineer · FastAPI & PostgreSQL”."><input id="hl" maxLength={120} value={f.headline} onChange={set("headline")} /></Field>
      <Field id="bio" label="Bio"><textarea id="bio" maxLength={2000} value={f.bio} onChange={set("bio")} /></Field>
      <div className="row">
        <div style={{ flex: "1 1 200px" }}><Field id="loc" label="Location"><input id="loc" maxLength={80} value={f.location} onChange={set("location")} /></Field></div>
        <div style={{ flex: "0 1 160px" }}><Field id="yrs" label="Years of experience"><input id="yrs" type="number" min={0} max={60} value={f.years_experience} onChange={set("years_experience")} /></Field></div>
      </div>
      <Field id="av" label="Profile photo URL" hint="Link to an image (https). Uploading photos comes later."><input id="av" type="url" value={f.avatar_url} onChange={set("avatar_url")} /></Field>
      <Field id="bn" label="Banner image URL"><input id="bn" type="url" value={f.banner_url} onChange={set("banner_url")} /></Field>
      <h3>Right now</h3>
      <Field id="bd" label="Currently building"><input id="bd" maxLength={200} value={f.currently_building} onChange={set("currently_building")} /></Field>
      <Field id="ln" label="Currently learning"><input id="ln" maxLength={200} value={f.currently_learning} onChange={set("currently_learning")} /></Field>
      <Field id="sk" label="Looking for"><input id="sk" maxLength={200} value={f.seeking} onChange={set("seeking")} /></Field>
      <label><input type="checkbox" checked={f.open_to_help} onChange={(e) => setF({ ...f, open_to_help: e.target.checked })} />I'm open to helping others</label>
      <p style={{ marginTop: ".75rem" }}><button className="primary">Save profile</button></p>
    </form>
  );
}

function Privacy({ initial, reload }: { initial: Settings; reload: () => void }) {
  const s = useSave();
  const [v, setV] = useState(initial);
  const apply = (patch: Partial<Settings>) => {
    const next = { ...v, ...patch };
    setV(next);
    s.run(async () => { await api("/me/profile", { method: "PATCH", body: patch }); reload(); });
  };
  const toggle = (k: keyof Settings, label: string, hint: string) => (
    <label key={k} style={{ display: "flex", gap: ".5rem", marginBottom: ".6rem", fontWeight: 500 }}>
      <input type="checkbox" checked={v[k] as boolean} onChange={(e) => apply({ [k]: e.target.checked } as Partial<Settings>)} style={{ marginTop: ".3rem" }} />
      <span>{label}<br /><span className="muted small">{hint}</span></span>
    </label>
  );
  return (
    <section className="card" aria-labelledby="priv-h">
      <h2 id="priv-h" style={{ marginTop: 0 }}>Privacy</h2>
      <p className="muted small">Changes apply immediately. Use “View as others see you” on your profile to check. Your email and anything you've read are never shown on your profile.</p>
      <Status s={s} />
      <Field id="vis" label="Who can see your profile">
        <select id="vis" value={v.visibility} onChange={(e) => apply({ visibility: e.target.value as Settings["visibility"] })}>
          <option value="public">Everyone, including visitors who aren't signed in</option>
          <option value="members">Signed-in members only</option>
          <option value="private">Only me (hidden from search and the people directory)</option>
        </select>
      </Field>
      {toggle("show_right_now", "Show my “Right now” section", "What you're building, learning, and looking for.")}
      {toggle("show_experience", "Show my work experience", "")}
      {toggle("show_activity", "Show my recent posts and comments", "")}
      {toggle("allow_contact", "Let signed-in members contact me on Telegram from my requests", "Shows your Telegram link on your help and collaboration posts.")}
      {toggle("resume_public", "Let signed-in members download my CV", "Your CV is private by default.")}
    </section>
  );
}

function Skills({ p, reload }: { p: Prof; reload: () => void }) {
  const s = useSave();
  const [skills, setSkills] = useState(p.skills.join(", "));
  const [interests, setInterests] = useState(p.interests.join(", "));
  const list = (t: string) => t.split(",").map((x) => x.trim()).filter(Boolean);
  return (
    <form className="card" aria-labelledby="skills-h" onSubmit={(e) => { e.preventDefault(); s.run(async () => { await api("/me/skills", { method: "PUT", body: { skills: list(skills), interests: list(interests) } }); reload(); }); }}>
      <h2 id="skills-h" style={{ marginTop: 0 }}>Skills & interests</h2>
      <Status s={s} />
      <Field id="sk1" label="Skills" hint="Comma-separated, e.g. Python, FastAPI, SQL"><input id="sk1" value={skills} onChange={(e) => setSkills(e.target.value)} /></Field>
      <Field id="sk2" label="Interests"><input id="sk2" value={interests} onChange={(e) => setInterests(e.target.value)} /></Field>
      <button className="primary">Save skills</button>
    </form>
  );
}

function Links({ p, reload }: { p: Prof; reload: () => void }) {
  const s = useSave();
  const [kind, setKind] = useState("github");
  const [url, setUrl] = useState("");
  return (
    <section className="card" aria-labelledby="links-h">
      <h2 id="links-h" style={{ marginTop: 0 }}>Links</h2>
      <Status s={s} />
      {p.links.map((l) => (
        <div className="row spread" key={l.id} style={{ marginBottom: ".4rem" }}>
          <span><b>{l.kind}</b> <span className="muted small">{l.url}</span></span>
          <button className="ghost danger" onClick={() => s.run(async () => { await api(`/me/links/${l.id}`, { method: "DELETE" }); reload(); }, "Removed")}>Remove</button>
        </div>
      ))}
      <form className="row" onSubmit={(e) => { e.preventDefault(); s.run(async () => { await api("/me/links", { method: "POST", body: { kind, url } }); setUrl(""); reload(); }, "Added"); }}>
        <label className="sr-only" htmlFor="lk">Type</label>
        <select id="lk" style={{ width: "auto" }} value={kind} onChange={(e) => setKind(e.target.value)}>
          {["github", "linkedin", "x", "telegram", "website", "resume", "other"].map((k) => <option key={k}>{k}</option>)}
        </select>
        <label className="sr-only" htmlFor="lu">URL</label>
        <input id="lu" type="url" required placeholder="https://…" style={{ flex: "1 1 220px" }} value={url} onChange={(e) => setUrl(e.target.value)} />
        <button>Add link</button>
      </form>
    </section>
  );
}

function Projects({ p, reload }: { p: Prof; reload: () => void }) {
  const s = useSave();
  const empty = { title: "", description: "", url: "", repo_url: "" };
  const [f, setF] = useState(empty);
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setF({ ...f, [k]: e.target.value });
  return (
    <section className="card" aria-labelledby="proj-h">
      <h2 id="proj-h" style={{ marginTop: 0 }}>Projects</h2>
      <p className="muted small">Projects are the strongest evidence on a profile. Add ones with code or a live link.</p>
      <Status s={s} />
      {p.projects.map((x) => (
        <div className="row spread" key={x.id} style={{ marginBottom: ".4rem" }}>
          <span><b>{x.title}</b></span>
          <button className="ghost danger" onClick={() => s.run(async () => { await api(`/me/projects/${x.id}`, { method: "DELETE" }); reload(); }, "Removed")}>Remove</button>
        </div>
      ))}
      <form onSubmit={(e) => { e.preventDefault(); s.run(async () => { await api("/me/projects", { method: "POST", body: { title: f.title, description: nz(f.description), url: nz(f.url), repo_url: nz(f.repo_url) } }); setF(empty); reload(); }, "Project added"); }}>
        <Field id="pt" label="Title"><input id="pt" required maxLength={120} value={f.title} onChange={set("title")} /></Field>
        <Field id="pd" label="What is it?"><textarea id="pd" maxLength={1000} style={{ minHeight: 70 }} value={f.description} onChange={set("description")} /></Field>
        <div className="row">
          <div style={{ flex: "1 1 200px" }}><Field id="pu" label="Live URL"><input id="pu" type="url" value={f.url} onChange={set("url")} /></Field></div>
          <div style={{ flex: "1 1 200px" }}><Field id="pr" label="Code repository URL"><input id="pr" type="url" value={f.repo_url} onChange={set("repo_url")} /></Field></div>
        </div>
        <button>Add project</button>
      </form>
    </section>
  );
}

function Experience({ p, reload }: { p: Prof; reload: () => void }) {
  const s = useSave();
  const empty = { title: "", company: "", start_year: "", end_year: "" };
  const [f, setF] = useState(empty);
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) => setF({ ...f, [k]: e.target.value });
  const num = (x: string) => (x === "" ? null : Number(x));
  return (
    <section className="card" aria-labelledby="exp-h">
      <h2 id="exp-h" style={{ marginTop: 0 }}>Work experience</h2>
      <Status s={s} />
      {(p.experience ?? []).map((x) => (
        <div className="row spread" key={x.id} style={{ marginBottom: ".4rem" }}>
          <span><b>{x.title}</b>{x.company && ` · ${x.company}`} <span className="muted small">{x.start_year ?? "?"}–{x.end_year ?? "present"}</span></span>
          <button className="ghost danger" onClick={() => s.run(async () => { await api(`/me/experience/${x.id}`, { method: "DELETE" }); reload(); }, "Removed")}>Remove</button>
        </div>
      ))}
      <form onSubmit={(e) => { e.preventDefault(); s.run(async () => { await api("/me/experience", { method: "POST", body: { title: f.title, company: nz(f.company), start_year: num(f.start_year), end_year: num(f.end_year) } }); setF(empty); reload(); }, "Added"); }}>
        <div className="row">
          <div style={{ flex: "1 1 200px" }}><Field id="et" label="Role"><input id="et" required maxLength={120} value={f.title} onChange={set("title")} /></Field></div>
          <div style={{ flex: "1 1 200px" }}><Field id="ec" label="Company"><input id="ec" maxLength={120} value={f.company} onChange={set("company")} /></Field></div>
          <div style={{ flex: "0 1 110px" }}><Field id="es" label="From"><input id="es" type="number" min={1970} max={2100} value={f.start_year} onChange={set("start_year")} /></Field></div>
          <div style={{ flex: "0 1 110px" }}><Field id="ee" label="To" hint="Blank = present"><input id="ee" type="number" min={1970} max={2100} value={f.end_year} onChange={set("end_year")} /></Field></div>
        </div>
        <button>Add experience</button>
      </form>
    </section>
  );
}

function Resume({ p, reload }: { p: Prof; reload: () => void }) {
  const s = useSave();
  const upload = async (file: File) => {
    const form = new FormData();
    form.append("file", file);
    await api("/me/resume", { method: "POST", form });
    reload();
  };
  return (
    <section className="card" aria-labelledby="cv-h">
      <h2 id="cv-h" style={{ marginTop: 0 }}>CV / résumé</h2>
      <p className="muted small">PDF only, up to 5 MB. Private by default; you choose above whether signed-in members can download it. You can also add an external résumé link under Links.</p>
      <Status s={s} />
      <p>{p.has_resume_file ? "A CV is uploaded." : "No CV uploaded."}</p>
      <div className="row">
        <label className="btn" style={{ margin: 0 }}>
          {p.has_resume_file ? "Replace PDF" : "Upload PDF"}
          <input type="file" accept="application/pdf" className="sr-only" onChange={(e) => { const f = e.target.files?.[0]; if (f) s.run(() => upload(f), "CV uploaded"); e.target.value = ""; }} />
        </label>
        {p.has_resume_file && <button className="danger" onClick={() => s.run(async () => { await api("/me/resume", { method: "DELETE" }); reload(); }, "CV deleted")}>Delete CV</button>}
      </div>
    </section>
  );
}

function Account({ username }: { username: string }) {
  const { logout } = useAuth();
  const router = useRouter();
  const s = useSave();
  const [cur, setCur] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  return (
    <>
      <form className="card" aria-labelledby="pw-h" onSubmit={(e) => { e.preventDefault(); s.run(async () => { await api("/auth/change-password", { method: "POST", body: { current_password: cur, new_password: next } }); setCur(""); setNext(""); }, "Password changed"); }}>
        <h2 id="pw-h" style={{ marginTop: 0 }}>Password</h2>
        <Status s={s} />
        <Field id="cp" label="Current password"><input id="cp" type="password" autoComplete="current-password" required value={cur} onChange={(e) => setCur(e.target.value)} /></Field>
        <Field id="np" label="New password" hint="At least 8 characters."><input id="np" type="password" autoComplete="new-password" required minLength={8} maxLength={72} value={next} onChange={(e) => setNext(e.target.value)} /></Field>
        <button>Change password</button>
      </form>
      <section className="card" aria-labelledby="del-h">
        <h2 id="del-h" style={{ marginTop: 0, color: "var(--danger)" }}>Delete account</h2>
        <p className="muted small">Removes your profile, CV, follows, saved items and notifications. Your posts and comments are replaced with “[deleted]”. This can't be undone.</p>
        <Field id="dc" label={`Type ${username} to confirm`}><input id="dc" value={confirm} onChange={(e) => setConfirm(e.target.value)} /></Field>
        <button className="danger" disabled={confirm !== username} onClick={async () => { await api("/auth/me", { method: "DELETE" }); logout(); router.push("/"); }}>Delete my account</button>
      </section>
    </>
  );
}

export default function SettingsPage() {
  const { me, ready } = useAuth();
  const router = useRouter();
  const [p, setP] = useState<Prof | null>(null);
  const [priv, setPriv] = useState<Settings | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const prof = await api<Prof>("/me/profile");
      setP(prof);
      setPriv(prof.settings);
    } catch (e) { setError((e as Error).message); }
  }, []);
  useEffect(() => { if (ready && !me) router.replace("/login"); else if (ready) load(); }, [ready, me, router, load]);

  if (!p || !me) return <><ErrorNote error={error} /><Loading /></>;
  return (
    <div className="stack" style={{ maxWidth: 760, margin: "0 auto" }}>
      <h1>Settings</h1>
      <p className="muted">XP {p.stats.xp} · level {p.stats.level} · reputation {p.stats.reputation}. <Link href={`/u/${me.username}`}>View my profile</Link></p>
      <Basics key={JSON.stringify([p.display_name, p.headline, p.bio])} p={p} reload={load} />
      {priv && <Privacy initial={priv} reload={load} />}
      <Skills p={p} reload={load} />
      <Links p={p} reload={load} />
      <Projects p={p} reload={load} />
      <Experience p={p} reload={load} />
      <Resume p={p} reload={load} />
      <Account username={me.username} />
    </div>
  );
}
