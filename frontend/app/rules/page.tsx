"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { ErrorNote, Loading } from "@/components/ui";

type Rules = {
  xp: { what: string; level_step: number; rules: { kind: string; points: number; daily_cap: number | null; label: string }[]; never_rewarded: string[] };
  reputation: { max_points_per_voter_per_author: number; note: string };
  badges: { key: string; name: string; description: string }[];
  streak: string;
};

export default function RulesPage() {
  const [r, setR] = useState<Rules | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { api<Rules>("/gamification/rules").then(setR).catch((e) => setError(e.message)); }, []);
  if (!r) return <><ErrorNote error={error} /><Loading /></>;
  return (
    <div className="stack" style={{ maxWidth: 760 }}>
      <h1>How points work</h1>
      <p className="muted">Everything on this page is generated from the rules the server actually enforces.</p>
      <section className="card">
        <h2 style={{ marginTop: 0 }}>XP — participation</h2>
        <p>{r.xp.what} Every {r.xp.level_step} XP is one level.</p>
        <ul>{r.xp.rules.map((x) => <li key={x.kind}><b>+{x.points} XP</b> — {x.label}</li>)}</ul>
        <p className="muted small">Never rewarded: {r.xp.never_rewarded.join("; ")}.</p>
      </section>
      <section className="card">
        <h2 style={{ marginTop: 0 }}>Reputation — trust</h2>
        <p>{r.reputation.note}</p>
      </section>
      <section className="card">
        <h2 style={{ marginTop: 0 }}>Badges</h2>
        <ul>{r.badges.map((b) => <li key={b.key}><b>{b.name}</b> — {b.description}</li>)}</ul>
      </section>
      <section className="card">
        <h2 style={{ marginTop: 0 }}>Streaks</h2>
        <p>{r.streak}</p>
      </section>
    </div>
  );
}
