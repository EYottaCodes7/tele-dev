"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useAuth } from "@/lib/auth";
import { ErrorNote, Field } from "@/components/ui";
import TelegramLogin from "@/components/TelegramLogin";

export default function RegisterPage() {
  const { register } = useAuth();
  const router = useRouter();
  const [f, setF] = useState({ email: "", username: "", display_name: "", password: "" });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) => setF({ ...f, [k]: e.target.value });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await register({ ...f, username: f.username.trim().toLowerCase(), display_name: f.display_name.trim() || undefined });
      router.push("/onboarding");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div style={{ maxWidth: 460, margin: "32px auto" }} className="card">
      <h1>Join Tele Dev</h1>
      <p className="muted">Find opportunities, show what you've built, and meet people to build with.</p>
      <ErrorNote error={error} />
      <form onSubmit={submit}>
        <Field id="email" label="Email"><input id="email" type="email" autoComplete="email" required value={f.email} onChange={set("email")} /></Field>
        <Field id="username" label="Username" hint="3–32 characters: lowercase letters, digits, underscore. This becomes your profile link.">
          <input id="username" autoComplete="username" required minLength={3} maxLength={32} value={f.username} onChange={set("username")} />
        </Field>
        <Field id="display_name" label="Display name (optional)"><input id="display_name" maxLength={80} value={f.display_name} onChange={set("display_name")} /></Field>
        <Field id="password" label="Password" hint="At least 8 characters.">
          <input id="password" type="password" autoComplete="new-password" required minLength={8} maxLength={72} value={f.password} onChange={set("password")} />
        </Field>
        <p className="muted small">By joining you agree to the <Link href="/terms">Terms</Link> and <Link href="/privacy">Privacy notice</Link>.</p>
        <button className="primary" disabled={busy}>{busy ? "Creating…" : "Create account"}</button>
      </form>
      <TelegramLogin next="/onboarding" />
      <p className="muted small" style={{ marginTop: 16 }}>Already a member? <Link href="/login">Sign in</Link></p>
    </div>
  );
}
