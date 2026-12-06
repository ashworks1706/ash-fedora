"use client";

// The Metrics page (/metrics/). Its content is in components/panels/.

import { MetricsGrid } from "@/components/panels/MetricsGrid";
import { PageHeader } from "@/components/shell/Shell";
import { usePoll, type Info, type Metrics } from "@/lib/api";

export default function MetricsPage() {
  const info = usePoll<Info>("/api/info", 10_000);
  const metrics = usePoll<Metrics>("/api/metrics", 2_000);
  return (
    <>
      <PageHeader title="Metrics" description="The last 10 minutes, live every 2 seconds while this page is open." />
      <MetricsGrid m={metrics.data} info={info.data} />
    </>
  );
}
