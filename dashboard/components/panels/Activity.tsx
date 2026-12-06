"use client";

// Top processes, tmux sessions and Tailscale devices.

import { SectionHead } from "@/components/ui";
import { fmt, type Info, type Metrics } from "@/lib/api";

export function Activity({ m, info }: { m: Metrics | null; info: Info | null }) {
  return (
    <section>
      <div className="grid g-two">
        <div>
          <SectionHead id="processes" title="Processes" hint="top by CPU" />
          <div className="card flush">
            <table className="table mono">
              <thead>
                <tr><th>PID</th><th>Name</th><th>User</th><th className="r">CPU</th><th className="r">Memory</th></tr>
              </thead>
              <tbody>
                {(m?.procs ?? []).map((p) => (
                  <tr key={p.pid}>
                    <td style={{ color: "var(--faint)" }}>{p.pid}</td>
                    <td className="name">{p.name}</td>
                    <td style={{ color: "var(--muted)" }}>{p.user}</td>
                    <td className="r">{p.cpu.toFixed(1)}%</td>
                    <td className="r">{fmt.bytes(p.rss, 0)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
        <div>
          <SectionHead id="sessions" title="tmux sessions" hint="t NAME to attach" />
          <div className="card flush list">
            {info?.tmux.length ? info.tmux.map((s) => (
              <div className="list-row" key={s.name}>
                <span className="mono"><span className={`dot ${s.attached ? "ok" : ""}`}
                  style={{ display: "inline-block", marginRight: 8 }} />{s.name}</span>
                <span className="meta">{s.windows} win · {s.attached ? `${s.attached} attached` : "detached"} · {fmt.ago(s.activity)}</span>
              </div>
            )) : <div className="list-row meta">No sessions</div>}
          </div>
          <SectionHead id="devices" title="Devices" hint="Tailscale" />
          <div className="card flush list">
            {info?.tailscale.peers.map((p) => (
              <div className="list-row" key={p.name}>
                <span><span className={`dot ${p.online ? "ok" : ""}`}
                  style={{ display: "inline-block", marginRight: 8 }} />{p.name}</span>
                <span className="meta mono">{p.os} · {p.ip}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
