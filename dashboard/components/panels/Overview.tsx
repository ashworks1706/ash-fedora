"use client";

// The home page: the machine at a glance, with links into the other pages.
//   MachineCard     live CPU/memory graph and the machine's details
//   StatCards       CPU, memory, GPU, disk, temperature, network, each with a small graph
//   ServiceList     every service with its status and an Open link
//   LaptopControls  screen light and brightness; whether the camera or mic is live
//   RecentActivity  the Laptop panel's use log and links saved by open-url, newest first

import Link from "next/link";
import { useEffect, useState } from "react";
import { Chart } from "@/components/Chart";
import { host, series } from "@/components/ui";
import { fmt, type Info, type Metrics, type Now } from "@/lib/api";

type LaptopStatus = {
  camera: { live: boolean };
  mic: { live: boolean };
  screen: { brightness: number | null; display: boolean; locked: boolean; light: boolean };
  log: { t: number; what: string; detail?: string; seconds?: number }[];
};
type SavedLink = { t: number; url: string };

/** GET a JSON endpoint every `every` ms. */
function usePolled<T>(path: string, every: number): [T | null, () => void] {
  const [data, setData] = useState<T | null>(null);
  const load = async () => {
    try { const r = await fetch(path, { cache: "no-store" }); if (r.ok) setData(await r.json()); } catch {}
  };
  useEffect(() => { load(); const t = setInterval(load, every); return () => clearInterval(t); }, [path, every]); // eslint-disable-line react-hooks/exhaustive-deps
  return [data, load];
}

export function Overview({ info, m }: { info: Info | null; m: Metrics | null }) {
  const [laptop, reloadLaptop] = usePolled<LaptopStatus>("/api/laptop", 5000);
  const [links] = usePolled<SavedLink[]>("/api/links", 15000);
  return (
    <>
      <MachineCard info={info} m={m} />
      <StatCards m={m} />
      <div className="grid g-overview">
        <ServiceList info={info} />
        <div className="stack">
          <LaptopControls laptop={laptop} reload={reloadLaptop} />
          <RecentActivity laptop={laptop} links={links} />
        </div>
      </div>
    </>
  );
}

/* ------------------------------------------------------------------ machine */

function MachineCard({ info, m }: { info: Info | null; m: Metrics | null }) {
  const now = (m?.now ?? {}) as Partial<Now>;
  const h = m?.history ?? [];
  const bat = now.battery;
  const details: [string, React.ReactNode][] = [
    ["Status", <span key="s" className="inline-status"><span className="dot ok" />Online</span>],
    ["Uptime", info ? fmt.duration(Date.now() / 1000 - info.boot_time) : "–"],
    ["System", info?.os ?? "–"],
    ["Kernel", <span key="k" className="mono">{info?.kernel ?? "–"}</span>],
    ["Tailnet", <span key="t" className="mono">{info?.tailscale.ip ?? "–"}</span>],
    ["Battery", bat ? `${bat.percent}%${bat.plugged ? " · plugged in" : ""}` : "–"],
    ["Power profile", now.power_profile ?? "–"],
    ["Disk", now.disk ? `${fmt.bytes(now.disk.free)} free of ${fmt.bytes(now.disk.total)}` : "–"],
  ];
  return (
    <div className="card machine">
      <div className="machine-preview">
        <div className="machine-preview-head">
          <span className="meta">CPU and memory · last 10 minutes</span>
          <span className="mono meta">{fmt.pct(now.cpu)} · {fmt.pct(now.mem)}</span>
        </div>
        <Chart times={h.map((p) => p.t)} max={100} height={150}
               series={[{ values: series(h, "cpu"), color: "var(--c1)", label: "CPU" },
                        { values: series(h, "mem"), color: "var(--c2)", label: "Memory" }]} />
      </div>
      <div className="machine-details">
        <div className="machine-name">
          <h2 className="mono">{info?.hostname ?? "…"}</h2>
          <span className="meta">{info?.cpu ?? ""}</span>
        </div>
        <dl className="details">
          {details.map(([k, v]) => (<div key={k}><dt>{k}</dt><dd>{v}</dd></div>))}
        </dl>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ stats */

function StatCards({ m }: { m: Metrics | null }) {
  const now = (m?.now ?? {}) as Partial<Now>;
  const h = m?.history ?? [];
  const times = h.map((p) => p.t);
  const gpuValue = now.nvidia?.util ?? now.igpu_detail?.util;
  const stats: { label: string; value: string; sub: string; key: keyof Now; max?: number; color: string }[] = [
    { label: "CPU", value: fmt.pct(now.cpu), sub: now.load ? `load ${now.load[0].toFixed(2)}` : "", key: "cpu", max: 100, color: "var(--c1)" },
    { label: "Memory", value: fmt.pct(now.mem), sub: now.mem_used ? `${fmt.bytes(now.mem_used)} used` : "", key: "mem", max: 100, color: "var(--c2)" },
    { label: "GPU", value: fmt.pct(gpuValue), sub: now.nvidia?.state === "active" ? "NVIDIA awake" : "NVIDIA asleep · AMD shown", key: now.nvidia?.state === "active" ? "dgpu" : "igpu", max: 100, color: "var(--c3)" },
    { label: "Temperature", value: now.temp_cpu != null ? `${Math.round(now.temp_cpu)}°C` : "–", sub: "CPU", key: "temp_cpu", max: 100, color: "var(--c4)" },
    { label: "Network", value: now.rx != null ? fmt.rate(now.rx) : "–", sub: now.tx != null ? `↑ ${fmt.rate(now.tx)}` : "", key: "rx", color: "var(--c1)" },
    { label: "Disk", value: now.disk ? `${Math.round(now.disk.percent)}%` : "–", sub: now.disk ? `${fmt.bytes(now.disk.used)} used` : "", key: "disk_w", color: "var(--c3)" },
  ];
  return (
    <div className="grid g-stats">
      {stats.map((s) => (
        <Link href="/metrics/" key={s.label} className="card stat">
          <span className="meta">{s.label}</span>
          <span className="stat-value">{s.value}</span>
          <span className="meta">{s.sub}</span>
          <Chart times={times} max={s.max} height={34} series={[{ values: series(h, s.key as never), color: s.color }]} />
        </Link>
      ))}
    </div>
  );
}

/* ------------------------------------------------------------------ services */

function ServiceList({ info }: { info: Info | null }) {
  const services = info?.services ?? [];
  const running = services.filter((s) => s.active).length;
  return (
    <div className="card flush">
      <div className="card-head padded">
        <span className="card-title">Services <span className="meta">{running} of {services.length} running</span></span>
        <Link href="/services/" className="meta link">Manage →</Link>
      </div>
      <div className="list">
        {services.map((s) => {
          const url = s.url ?? (s.port ? `https://${host()}:${s.port}` : null);
          return (
            <div className="list-row" key={s.id}>
              <span className="service-name">
                <span className={`dot ${s.active ? (s.public ? "warn" : "ok") : ""}`} />
                <span>{s.name}</span>
                <span className="meta service-desc">{s.desc}</span>
              </span>
              {url && s.active && !s.public
                ? <a className="btn small" href={url} target="_blank" rel="noreferrer">Open</a>
                : <span className="meta">{s.active ? "running" : "stopped"}</span>}
            </div>
          );
        })}
        {!services.length && <div className="list-row meta">Loading…</div>}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ laptop */

function LaptopControls({ laptop, reload }: { laptop: LaptopStatus | null; reload: () => void }) {
  const screen = laptop?.screen;
  const send = async (path: string, body: object) => {
    await fetch(`/api/laptop/${path}`, { method: "POST", headers: { "X-Dashboard": "1", "Content-Type": "application/json" }, body: JSON.stringify(body) });
    reload();
  };
  return (
    <div className="card">
      <div className="card-head">
        <span className="card-title">Laptop</span>
        <Link href="/laptop/" className="meta link">Camera, mic, speakers →</Link>
      </div>
      <div className="laptop-quick">
        <span className="meta">
          Screen {screen ? (screen.display ? `on, ${screen.brightness ?? "?"}%` : "off") : "…"}
          {screen?.locked ? " · locked" : ""}
          {laptop?.camera.live ? " · camera live" : ""}{laptop?.mic.live ? " · mic live" : ""}
        </span>
        <span className="btns">
          <button className="btn small" onClick={() => send("screen/brightness", { percent: 10 })}>Low</button>
          <button className="btn small" onClick={() => send("screen/brightness", { percent: 100 })}>High</button>
          <button className={`btn small ${screen?.light ? "primary" : ""}`} onClick={() => send("screen/light", { on: !screen?.light })}>
            {screen?.light ? "Light off" : "Light"}</button>
        </span>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ activity */

function RecentActivity({ laptop, links }: { laptop: LaptopStatus | null; links: SavedLink[] | null }) {
  const items = [
    ...(laptop?.log ?? []).map((u) => ({ t: u.t, text: u.what + (u.detail ? ` · ${u.detail}` : ""), kind: "Laptop" })),
    ...(links ?? []).map((l) => ({ t: l.t, text: l.url, kind: "Link" })),
  ].sort((a, b) => b.t - a.t).slice(0, 6);
  return (
    <div className="card flush">
      <div className="card-head padded"><span className="card-title">Recent activity</span></div>
      <div className="list">
        {items.length ? items.map((it, i) => (
          <div className="list-row" key={i}>
            <span className="activity-text"><span className="badge">{it.kind}</span> {it.text}</span>
            <span className="meta">{fmt.ago(it.t)}</span>
          </div>
        )) : <div className="list-row meta">Nothing yet.</div>}
      </div>
    </div>
  );
}
