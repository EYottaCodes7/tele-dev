"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Bell, Bookmark, Compass, Handshake, LogOut, MessagesSquare, Settings, Shield, Users } from "lucide-react";
import { useAuth } from "@/lib/auth";
import Logo from "./Logo";

const LINKS = [
  { href: "/", label: "Discover", Icon: Compass },
  { href: "/board", label: "Board", Icon: Handshake },
  { href: "/community", label: "Community", Icon: MessagesSquare },
  { href: "/people", label: "People", Icon: Users },
];

export default function Shell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const router = useRouter();
  const { me, ready, unread, logout } = useAuth();
  const current = (href: string) => ((href === "/" ? path === "/" : path.startsWith(href)) ? "page" : undefined);

  return (
    <>
      <a className="skip" href="#main">Skip to content</a>
      <header className="topbar">
        <div className="topbar-inner">
          <Link href="/" className="logo" aria-label="Tele Dev home"><Logo />Tele Dev</Link>
          <nav className="nav" aria-label="Main">
            {LINKS.map((l) => <Link key={l.href} href={l.href} aria-current={current(l.href)}>{l.label}</Link>)}
          </nav>
          <div className="right">
            {ready && me ? (
              <>
                <Link href="/saved" className="btn ghost desk" aria-label="Saved"><Bookmark className="icon" /></Link>
                <Link href="/notifications" className="btn ghost" aria-label={`Notifications${unread ? `, ${unread} unread` : ""}`}>
                  <Bell className="icon" />{unread > 0 && <span className="badge-dot live">{unread}</span>}
                </Link>
                {me.role === "admin" && <Link href="/admin" className="btn ghost desk" aria-label="Admin"><Shield className="icon" /></Link>}
                <Link href="/settings" className="btn ghost desk" aria-label="Settings"><Settings className="icon" /></Link>
                <Link href={`/u/${me.username}`} className="btn desk">@{me.username}</Link>
                <button className="ghost" aria-label="Sign out" onClick={async () => { await logout(); router.push("/"); }}><LogOut className="icon" /></button>
              </>
            ) : ready ? (
              <>
                <Link href="/login" className="btn ghost">Sign in</Link>
                <Link href="/register" className="btn light">Join</Link>
              </>
            ) : null}
          </div>
        </div>
      </header>
      <main id="main" className="container">{children}</main>
      <footer className="site-footer">
        <hr className="divider" />
        <p>
          Tele Dev · <Link href="/rules">How points work</Link> · <Link href="/feedback">Feedback</Link> · <Link href="/privacy">Privacy</Link> · <Link href="/terms">Terms</Link>
        </p>
        <p>Posts from Telegram channels stay with their authors. Each links back to the original.</p>
      </footer>
      <nav className="bottomnav" aria-label="Main (mobile)">
        {LINKS.map(({ href, label, Icon }) => (
          <Link key={href} href={href} aria-current={current(href)}><Icon className="icon" />{label}</Link>
        ))}
        <Link href={me ? `/u/${me.username}` : "/login"} aria-current={me && path.startsWith("/u/") ? "page" : undefined}>
          <Users className="icon" />{me ? "Me" : "Sign in"}
        </Link>
      </nav>
    </>
  );
}
