"use client";

// The Overview page (/). Its content is in components/panels/.

import { Overview } from "@/components/panels/Overview";
import { PageHeader } from "@/components/shell/Shell";
import { host } from "@/components/ui";
import { usePoll, type Info, type Metrics } from "@/lib/api";

export default function OverviewPage() {
  const info = usePoll<Info>("/api/info", 10_000);
  const metrics = usePoll<Metrics>("/api/metrics", 2_000);
  return (
    <>
      <PageHeader title="Overview" description={info.data ? `${info.data.os} · ${info.data.cpu}` : " "}
        actions={<>
          <a className="btn" href={`https://${host()}:8445`} target="_blank" rel="noreferrer">Terminal</a>
          <a className="btn primary" href={`https://${host()}:8444`} target="_blank" rel="noreferrer">VS Code</a>
        </>} />
      <Overview info={info.data} m={metrics.data} />
    </>
  );
}
