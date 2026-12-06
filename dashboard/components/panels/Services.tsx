"use client";

// The service cards: open, start and stop each service (GET /api/info, POST /api/<service>/start|stop).

import { useState } from "react";
import { host, SectionHead } from "@/components/ui";
import { serviceAction, type Info, type Service } from "@/lib/api";

function ServiceCard({ s, onChange }: { s: Service; onChange: () => void }) {
  const [busy, setBusy] = useState(false);
  const url = s.url ?? (s.port ? `https://${host()}:${s.port}` : null);
  const toggle = async () => {
    const action = s.active ? "stop" : "start";
    if (action === "stop" && !confirm(`Stop ${s.name}?`)) return;
    setBusy(true);
    await serviceAction(s.id, action);
    setTimeout(() => { setBusy(false); onChange(); }, 700);
  };
  const live = s.public ? "warn" : "ok";
  return (
    <div className="card">
      <div className="card-head">
        <span className="card-title"><span className={`dot ${s.active ? live : ""}`} />{s.name}</span>
        {s.public ? <span className="badge public">public</span>
          : s.port ? <span className="badge mono">:{s.port}</span>
          : <span className="badge">{s.id === "sunshine" ? "Moonlight app" : s.id === "claude" ? "Claude app" : "background"}</span>}
      </div>
      <div className="card-desc">{s.desc}</div>
      <div className="card-foot">
        <span className="mono" style={{ color: "var(--faint)", fontSize: 12 }}>
          {s.active ? (s.public ? "sharing publicly" : "running") : s.public ? "not shared" : "stopped"}
          {s.local ? ` · local ${s.local}` : ""}
        </span>
        <span className="btns">
          {url && !s.public && (
            <a className={`btn primary${s.active ? "" : " disabled"}`} href={s.active ? url : undefined}
               target="_blank" rel="noreferrer" aria-disabled={!s.active}
               style={s.active ? undefined : { opacity: 0.4, pointerEvents: "none" }}>Open</a>
          )}
          {(!s.public || s.active) && (
            <button className={`btn${s.active ? " danger" : ""}`} disabled={busy} onClick={toggle}>
              {busy ? "…" : s.active ? (s.public ? "Stop sharing" : "Stop") : "Start"}
            </button>
          )}
        </span>
      </div>
    </div>
  );
}

export function Services({ info, onChange }: { info: Info | null; onChange: () => void }) {
  return (
    <section>
      <SectionHead id="services" title="Services" hint="tailnet only unless marked public" />
      <div className="grid g-services">
        {info ? info.services.map((s) => <ServiceCard key={s.id} s={s} onChange={onChange} />)
          : <div className="card skeleton">Loading services…</div>}
      </div>
    </section>
  );
}
