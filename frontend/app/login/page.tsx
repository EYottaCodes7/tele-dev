"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useAuth } from "@/lib/auth";
import { ErrorNote, Field } from "@/components/ui";
import TelegramLogin from "@/components/TelegramLogin";

export default function LoginPage() {
  const { login } = useAuth();
  const router = useRouter();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(identifier.trim(), password);
      router.push("/");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div style={{ maxWidth: 420, margin: "32px auto" }} className="card">
      <h1>Sign in</h1>
      <ErrorNote error={error} />
      <form onSubmit={submit}>
        <Field id="identifier" label="Username or email">
          <input id="identifier" autoComplete="username" required value={identifier} onChange={(e) => setIdentifier(e.target.value)} />
        </Field>
        <Field id="password" label="Password">
          <input id="password" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <button className="primary" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
      </form>
      <TelegramLogin />
      <p className="muted small" style={{ marginTop: 16 }}>
        New here? <Link href="/register">Create an account</Link>. Forgot your password? Use <Link href="/feedback">feedback</Link> and we&apos;ll reset it for you.
      </p>
    </div>
  );
}
