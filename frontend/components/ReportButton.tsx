"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { ErrorNote } from "./ui";

const REASONS: [string, string][] = [
  ["spam", "Spam"], ["abuse", "Abuse or harassment"], ["scam", "Scam or fraud"],
  ["off_topic", "Off topic"], ["privacy", "Privacy concern"], ["other", "Something else"],
];

export default function ReportButton({ targetType, targetId }: { targetType: "post" | "comment" | "user" | "item"; targetId: number }) {
  const { me } = useAuth();
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("spam");
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);
  if (!me) return null;
  if (done) return <span className="muted small" role="status">Thanks — we'll review this.</span>;
  const send = async () => {
    setError(null);
    try {
      await api("/reports", { method: "POST", body: { target_type: targetType, target_id: targetId, reason } });
      setDone(true);
    } catch (e) {
      setError((e as Error).message);
    }
  };
  if (!open) return <button className="ghost small" onClick={() => setOpen(true)}>Report</button>;
  return (
    <span className="row">
      <label className="sr-only" htmlFor={`r-${targetType}-${targetId}`}>Reason</label>
      <select id={`r-${targetType}-${targetId}`} value={reason} onChange={(e) => setReason(e.target.value)} style={{ width: "auto" }}>
        {REASONS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
      </select>
      <button className="danger" onClick={send}>Send report</button>
      <button className="ghost" onClick={() => setOpen(false)}>Cancel</button>
      <ErrorNote error={error} />
    </span>
  );
}
