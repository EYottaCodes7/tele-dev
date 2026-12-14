"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { ErrorNote } from "./ui";

declare global {
  interface Window {
    onTelegramAuth?: (user: Record<string, unknown>) => void;
  }
}

/** "Sign in with Telegram". Renders nothing unless the server has a bot configured. */
export default function TelegramLogin({ next = "/" }: { next?: string }) {
  const { loginWithTelegram } = useAuth();
  const router = useRouter();
  const box = useRef<HTMLDivElement>(null);
  const [bot, setBot] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<{ telegram_bot_username: string | null }>("/config").then((c) => setBot(c.telegram_bot_username)).catch(() => setBot(null));
  }, []);

  useEffect(() => {
    if (!bot || !box.current) return;
    window.onTelegramAuth = async (user) => {
      setError(null);
      try {
        await loginWithTelegram(user);
        router.push(next);
      } catch (e) {
        setError((e as Error).message);
      }
    };
    const s = document.createElement("script");
    s.async = true;
    s.src = "https://telegram.org/js/telegram-widget.js?22";
    s.setAttribute("data-telegram-login", bot);
    s.setAttribute("data-size", "large");
    s.setAttribute("data-radius", "20");
    s.setAttribute("data-onauth", "onTelegramAuth(user)");
    box.current.appendChild(s);
    const el = box.current;
    return () => { el.innerHTML = ""; delete window.onTelegramAuth; };
  }, [bot, loginWithTelegram, next, router]);

  if (!bot) return null;
  return (
    <div style={{ marginTop: 16 }}>
      <div className="divider" />
      <p className="muted small">Or continue with Telegram</p>
      <div ref={box} />
      <ErrorNote error={error} />
    </div>
  );
}
