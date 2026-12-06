"use client";

// Small pieces shared by the panels: section headings, metric cards, chart legends.
import { useState } from "react";
import type { Point } from "@/lib/api";

export const host = () => (typeof window === "undefined" ? "" : window.location.hostname);
export const series = (h: Point[], key: keyof Point) => h.map((p) => (p[key] as number | null) ?? null);

export function SectionHead({ id, title, hint }: { id?: string; title: string; hint?: string }) {
  return (
    <div className="section-head" id={id}>
      <h2>{title}</h2>
      {hint && <span className="hint">{hint}</span>}
    </div>
  );
}

export function MetricCard({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="card">
      <div className="card-head"><span className="card-desc">{title}</span></div>
      {children}
    </div>
  );
}

export function Legend({ items }: { items: [string, string][] }) {
  return (
    <div className="legend">
      {items.map(([label, color]) => <span key={label}><i style={{ background: color }} />{label}</span>)}
    </div>
  );
}

/** A command with a copy button and a note. */
export function Cmd({ text, note }: { text: string; note: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <button className="cmd mono" onClick={async () => {
      try { await navigator.clipboard.writeText(text); setCopied(true); setTimeout(() => setCopied(false), 1400); } catch {}
    }}>
      <span className="prompt">$</span>
      <span className="text">{text}</span>
      <span className={`note${copied ? " copied" : ""}`}>{copied ? "copied" : note}</span>
    </button>
  );
}
