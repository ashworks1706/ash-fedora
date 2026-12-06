"use client";

// The frame around every page: the header (machine name, status), the tabs, the footer.
// To add a page: create app/<name>/page.tsx and add it to TABS.

import Link from "next/link";
import { usePathname } from "next/navigation";
import { usePoll, type Info } from "@/lib/api";

export const TABS: { href: string; label: string }[] = [
  { href: "/", label: "Overview" },
  { href: "/services/", label: "Services" },
  { href: "/laptop/", label: "Laptop" },
  { href: "/ai/", label: "AI" },
  { href: "/metrics/", label: "Metrics" },
  { href: "/activity/", label: "Activity" },
  { href: "/links/", label: "Links" },
  { href: "/docs/", label: "Docs" },
];

export function Shell({ children }: { children: React.ReactNode }) {
  const path = usePathname() || "/";
  const info = usePoll<Info>("/api/info", 15_000);
  const online = !info.error && info.data != null;
  const isActive = (href: string) => (href === "/" ? path === "/" : path.startsWith(href.replace(/\/$/, "")));

  return (
    <>
      <header className="shell-header">
        <div className="shell-top wrap">
          <Link href="/" className="brand">
            <span className="brand-mark mono">~</span>
            <span className="mono">{info.data?.hostname ?? "ash-fedora"}</span>
          </Link>
          <span className="crumb">/</span>
          <span className={`status-pill ${online ? "ok" : "bad"}`}>
            <span className={`dot ${online ? "ok" : ""}`} />{online ? "Online" : "API unreachable"}
          </span>
          <span className="spacer" />
          {info.data && (
            <span className="owner" title={`Signed in through Tailscale as ${info.data.tailscale.user}`}>
              {info.data.tailscale.user.slice(0, 1).toUpperCase()}
            </span>
          )}
        </div>
        <nav className="tabs wrap" aria-label="Pages">
          {TABS.map((t) => (
            <Link key={t.href} href={t.href} className={`tab ${isActive(t.href) ? "active" : ""}`}
                  aria-current={isActive(t.href) ? "page" : undefined}>{t.label}</Link>
          ))}
        </nav>
      </header>

      <main className="wrap page">
        {info.error && (
          <div className="banner">Can&apos;t reach the dashboard API ({info.error}). Check
            <span className="mono"> systemctl --user status dashboard-api</span> on the laptop.</div>
        )}
        {children}
      </main>

      <footer className="shell-footer">
        <div className="wrap mono">
          <span>{info.data?.tailscale.host ?? ""}</span>
          <span>private to your Tailscale devices · plugged in = always reachable</span>
        </div>
      </footer>
    </>
  );
}

/** The title row at the top of each page. */
export function PageHeader({ title, description, actions }: {
  title: string; description?: React.ReactNode; actions?: React.ReactNode;
}) {
  return (
    <div className="page-header">
      <div>
        <h1>{title}</h1>
        {description && <p>{description}</p>}
      </div>
      {actions && <div className="btns">{actions}</div>}
    </div>
  );
}
