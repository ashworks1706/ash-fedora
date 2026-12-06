"use client";

// The Activity page (/activity/). Its content is in components/panels/.

import { Activity } from "@/components/panels/Activity";
import { PageHeader } from "@/components/shell/Shell";
import { usePoll, type Info, type Metrics } from "@/lib/api";

export default function ActivityPage() {
  const info = usePoll<Info>("/api/info", 10_000);
  const metrics = usePoll<Metrics>("/api/metrics", 2_000);
  return (
    <>
      <PageHeader title="Activity" description="What runs on the laptop: top processes, tmux sessions and your Tailscale devices." />
      <Activity m={metrics.data} info={info.data} />
    </>
  );
}
