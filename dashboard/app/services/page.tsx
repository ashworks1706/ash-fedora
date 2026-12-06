"use client";

// The Services page (/services/). Its content is in components/panels/.

import { Services } from "@/components/panels/Services";
import { PageHeader } from "@/components/shell/Shell";
import { usePoll, type Info } from "@/lib/api";

export default function ServicesPage() {
  const info = usePoll<Info>("/api/info", 10_000);
  return (
    <>
      <PageHeader title="Services" description="Everything the laptop serves to your devices. Tailnet only, unless marked public." />
      <Services info={info.data} onChange={info.refresh} />
    </>
  );
}
