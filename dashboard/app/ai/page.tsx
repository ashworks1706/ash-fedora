"use client";

// The AI page (/ai/). Its content is in components/panels/.

import { AI } from "@/components/panels/AI";
import { PageHeader } from "@/components/shell/Shell";
import { usePoll, type Info, type Metrics } from "@/lib/api";

export default function AIPage() {
  const info = usePoll<Info>("/api/info", 10_000);
  const metrics = usePoll<Metrics>("/api/metrics", 2_000);
  return (
    <>
      <PageHeader title="Local AI" description="llama-swap and llama.cpp: one OpenAI-compatible endpoint for chat, your projects and Hermes." />
      <AI info={info.data} m={metrics.data} />
    </>
  );
}
