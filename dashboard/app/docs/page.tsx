"use client";

// The Docs page (/docs/). Its content is in components/panels/.

import { Commands } from "@/components/panels/Commands";
import { Docs } from "@/components/panels/Docs";
import { PageHeader } from "@/components/shell/Shell";
import { usePoll, type Info } from "@/lib/api";

export default function DocsPage() {
  const info = usePoll<Info>("/api/info", 10_000);
  return (
    <>
      <PageHeader title="Docs" description="Commands to copy, and the guides for this setup." />
      <Commands info={info.data} />
      <Docs />
    </>
  );
}
