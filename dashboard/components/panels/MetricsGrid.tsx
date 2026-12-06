"use client";

// Live graphs: CPU, memory, GPUs, network, disk, temperatures, fans (GET /api/metrics).

import { Chart } from "@/components/Chart";
import { series, SectionHead, MetricCard, Legend } from "@/components/ui";
import { fmt, type Info, type Metrics, type Now } from "@/lib/api";

export function MetricsGrid({ m, info }: { m: Metrics | null; info: Info | null }) {
  const now = (m?.now ?? {}) as Partial<Now>;
  const h = m?.history ?? [];
  const times = h.map((p) => p.t);
  if (!m || now.cpu == null) {
    return (
      <section>
        <SectionHead id="metrics" title="System" />
        <div className="card skeleton">Collecting samples…</div>
      </section>
    );
  }
  const nv = now.nvidia ?? { state: "unknown" };
  const ig = now.igpu_detail;
  const temps = now.temps ?? {};
  const bat = now.battery;
  const disk = now.disk;

  return (
    <section>
      <SectionHead id="metrics" title="System" hint="last 10 minutes · live every 2 s while open" />
      <div className="grid g-metrics">
        <MetricCard title="CPU">
          <div className="metric-value mono">{fmt.pct(now.cpu)}<small>{info?.cores ?? ""} threads</small></div>
          <div className="cores" aria-label="per-core usage">
            {(now.cores ?? []).map((c, i) => <div key={i} className="core"><span style={{ height: `${c}%` }} /></div>)}
          </div>
          <Chart times={times} series={[{ values: series(h, "cpu"), color: "var(--c1)", label: "CPU" }]} max={100} />
          <div className="metric-row mono">
            load <b>{now.load?.map((l) => l.toFixed(2)).join(" ")}</b>
          </div>
        </MetricCard>

        <MetricCard title="Memory">
          <div className="metric-value mono">
            {fmt.bytes(now.mem_used ?? 0)}<small>/ {fmt.bytes(now.mem_total ?? 0, 0)}</small>
          </div>
          <Chart times={times} series={[{ values: series(h, "mem"), color: "var(--c2)", label: "Memory" },
                          { values: series(h, "swap"), color: "var(--c4)", label: "Swap" }]} max={100} />
          <Legend items={[[`RAM ${fmt.pct(now.mem)}`, "var(--c2)"],
                          [`Swap ${fmt.bytes(now.swap_used ?? 0)}`, "var(--c4)"]]} />
        </MetricCard>

        <MetricCard title="Network">
          <div className="metric-value mono">
            ↓ {fmt.rate(now.rx ?? 0)}<small>↑ {fmt.rate(now.tx ?? 0)}</small>
          </div>
          <Chart times={times} series={[{ values: series(h, "rx"), color: "var(--c3)", label: "Download" },
                          { values: series(h, "tx"), color: "var(--c1)", label: "Upload" }]} />
          <Legend items={[["Download", "var(--c3)"], ["Upload", "var(--c1)"]]} />
        </MetricCard>

        <MetricCard title="GPU">
          <div className="metric-value mono">
            {fmt.pct(ig?.util)}<small>Radeon 780M</small>
          </div>
          <Chart times={times} series={[{ values: series(h, "igpu"), color: "var(--c2)", label: "iGPU" },
                          { values: series(h, "dgpu"), color: "var(--c3)", label: "dGPU" }]} max={100} />
          <div className="metric-row mono">
            <span>VRAM <b>{ig ? `${fmt.bytes(ig.mem_used * 2 ** 20, 0)} / ${fmt.bytes(ig.mem_total * 2 ** 20, 0)}` : "–"}</b></span>
            <span>
              NVIDIA <b>{nv.state === "suspended" ? "sleeping"
                : nv.util != null ? `${fmt.pct(nv.util)} · ${nv.temp}°C · ${nv.power ?? "–"} W`
                : nv.state}</b>
            </span>
          </div>
        </MetricCard>

        <MetricCard title="Thermals & power">
          <div className="metric-value mono">
            {temps.k10temp != null ? `${Math.round(temps.k10temp)}°C` : "–"}<small>CPU</small>
          </div>
          <Chart times={times} series={[{ values: series(h, "temp_cpu"), color: "var(--c4)", label: "CPU °C" },
                          { values: series(h, "temp_gpu"), color: "var(--c2)", label: "GPU °C" }]} max={100} />
          <div className="metric-row mono">
            <span>GPU <b>{temps.amdgpu != null ? `${Math.round(temps.amdgpu)}°C` : "–"}</b></span>
            <span>SSD <b>{temps.nvme != null ? `${Math.round(temps.nvme)}°C` : "–"}</b></span>
          </div>
          {bat && (
            <div className="metric-row mono">
              <span>Battery <b>{bat.percent}%</b> {bat.plugged ? "· plugged in" : "· on battery"}
                {bat.secs_left ? ` · ${fmt.duration(bat.secs_left)} left` : ""}</span>
            </div>
          )}
        </MetricCard>

        <MetricCard title="Fans">
          <div className="metric-value mono">
            {now.fans?.length ? now.fans.map((f) => f.rpm.toLocaleString()).join(" / ") : "–"}<small>rpm</small>
          </div>
          <Chart times={times} series={[{ values: series(h, "fan_cpu"), color: "var(--c1)", label: "CPU fan" },
                                        { values: series(h, "fan_gpu"), color: "var(--c3)", label: "GPU fan" }]} />
          <Legend items={(now.fans ?? []).map((f, i): [string, string] => [`${f.name} ${f.rpm.toLocaleString()} rpm`, i ? "var(--c3)" : "var(--c1)"])} />
          <div className="metric-row mono">
            <span>profile <b>{now.power_profile ? ({ "low-power": "quiet", performance: "performance", balanced: "balanced", quiet: "quiet" }[now.power_profile] ?? now.power_profile) : "–"}</b></span>
            <span>{(now.fans ?? []).every((f) => f.rpm === 0) && now.fans?.length ? "fans off" : ""}</span>
          </div>
        </MetricCard>

        <MetricCard title="Disk">
          <div className="metric-value mono">
            {disk ? fmt.bytes(disk.used, 0) : "–"}<small>/ {disk ? fmt.bytes(disk.total, 0) : "–"}</small>
          </div>
          <div className="bar"><span style={{ width: `${disk?.percent ?? 0}%` }} /></div>
          <Chart times={times} series={[{ values: series(h, "disk_r"), color: "var(--c3)", label: "Read" },
                          { values: series(h, "disk_w"), color: "var(--c4)", label: "Write" }]} />
          <Legend items={[[`Read ${fmt.rate(now.disk_r ?? 0)}`, "var(--c3)"],
                          [`Write ${fmt.rate(now.disk_w ?? 0)}`, "var(--c4)"]]} />
        </MetricCard>
      </div>
    </section>
  );
}
