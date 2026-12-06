"use client";

// The Links page (/links/). Its content is in components/panels/.

import { Links } from "@/components/panels/Links";
import { PageHeader } from "@/components/shell/Shell";

export default function LinksPage() {
  return (
    <>
      <PageHeader title="Links" description="Pages the laptop tried to open while it was locked, and finishing a login that ends on localhost." />
      <Links />
    </>
  );
}
