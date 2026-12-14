"use client";

import { useEffect, useState, type ReactNode } from "react";
import type { Person } from "@/lib/api";

export function Avatar({ person, large }: { person: Pick<Person, "display_name" | "avatar_url">; large?: boolean }) {
  const cls = `avatar${large ? " lg" : ""}`;
  if (person.avatar_url) {
    // eslint-disable-next-line @next/next/no-img-element
    return <img className={cls} src={person.avatar_url} alt="" loading="lazy" referrerPolicy="no-referrer" />;
  }
  return (
    <span className={cls} aria-hidden="true">
      {person.display_name.trim().charAt(0).toUpperCase() || "?"}
    </span>
  );
}

export function timeAgo(iso: string): string {
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
  if (s < 86400 * 7) return `${Math.floor(s / 86400)}d ago`;
  return new Date(iso).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

export function Time({ iso }: { iso: string }) {
  // Render nothing on the server pass so relative times never cause hydration mismatches.
  const [t, setT] = useState("");
  useEffect(() => setT(timeAgo(iso)), [iso]);
  return <time dateTime={iso} title={new Date(iso).toLocaleString()}>{t}</time>;
}

export function ErrorNote({ error }: { error: string | null }) {
  if (!error) return null;
  return <div role="alert" className="alert error">{error}</div>;
}

export function Info({ children }: { children: ReactNode }) {
  return <div role="status" className="alert info">{children}</div>;
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="empty card">
      <h3>{title}</h3>
      {children}
    </div>
  );
}

export function Loading({ label = "Loading…" }: { label?: string }) {
  return <p role="status" className="muted" style={{ padding: "1rem" }}>{label}</p>;
}

export function Chips<T extends string>({
  options, value, onChange, label,
}: { options: { key: T | ""; label: string; count?: number }[]; value: T | ""; onChange: (v: T | "") => void; label: string }) {
  return (
    <div className="chips" role="group" aria-label={label}>
      {options.map((o) => (
        <button key={o.key || "all"} type="button" className="chip" aria-pressed={value === o.key} onClick={() => onChange(o.key)}>
          {o.label}{typeof o.count === "number" ? ` · ${o.count}` : ""}
        </button>
      ))}
    </div>
  );
}

export function Field({ label, hint, children, id }: { label: string; hint?: string; children: ReactNode; id: string }) {
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {children}
      {hint && <div className="hint">{hint}</div>}
    </div>
  );
}

export function useDebounced<T>(value: T, ms = 300): T {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms);
    return () => clearTimeout(t);
  }, [value, ms]);
  return v;
}
