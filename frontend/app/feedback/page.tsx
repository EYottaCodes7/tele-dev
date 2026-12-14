"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { ErrorNote, Field, Info } from "@/components/ui";

export default function FeedbackPage() {
  const [message, setMessage] = useState("");
  const [contact, setContact] = useState("");
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try { await api("/feedback", { method: "POST", body: { message, contact: contact || null } }); setDone(true); }
    catch (err) { setError((err as Error).message); }
  };

  if (done) return <div style={{ maxWidth: 560, margin: "2rem auto" }}><Info>Thank you — your feedback was received.</Info></div>;
  return (
    <form onSubmit={submit} className="card" style={{ maxWidth: 560, margin: "2rem auto" }}>
      <h1>Send feedback</h1>
      <p className="muted">Tell us what's confusing, broken, or missing. To report a specific post or person, use the Report button on it.</p>
      <ErrorNote error={error} />
      <Field id="m" label="Your message"><textarea id="m" required minLength={3} maxLength={3000} value={message} onChange={(e) => setMessage(e.target.value)} /></Field>
      <Field id="c" label="How can we reach you? (optional)"><input id="c" maxLength={200} value={contact} onChange={(e) => setContact(e.target.value)} /></Field>
      <button className="primary">Send</button>
    </form>
  );
}
