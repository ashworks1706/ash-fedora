"use client";

// The Laptop page (/laptop/). Its content is in components/panels/.

import { Laptop } from "@/components/panels/Laptop";
import { PageHeader } from "@/components/shell/Shell";

export default function LaptopPage() {
  return (
    <>
      <PageHeader title="Laptop" description="The laptop's camera, microphone, speakers and screen. Streams stop after 10 minutes, and the laptop shows a red notice while the camera or mic is live." />
      <Laptop />
    </>
  );
}
