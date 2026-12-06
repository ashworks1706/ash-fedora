"use client";

// Links to the guides and to the tools this setup uses.

import { SectionHead } from "@/components/ui";

const DOCS: [string, string, string][] = [
  ["Map of the machine", "https://github.com/ashworks1706/ash-fedora/blob/main/docs/MAP.md", "Every part: port, file, log, how to restart it"],
  ["Maintenance", "https://github.com/ashworks1706/ash-fedora/blob/main/docs/MAINTENANCE.md", "Monthly routine, updates, disk space"],
  ["Setup guide", "https://github.com/ashworks1706/ash-fedora/blob/main/docs/REMOTE.md", "How this dashboard and remote access are set up"],
  ["Project repo", "https://github.com/ashworks1706/ash-fedora", "Configs, scripts and installer"],
  ["Tailscale Serve & Funnel", "https://tailscale.com/kb/1312/serve", "Private HTTPS addresses and public links"],
  ["Tailscale SSH", "https://tailscale.com/kb/1193/tailscale-ssh", "Key-less SSH between your devices"],
  ["Taildrop", "https://tailscale.com/kb/1106/taildrop", "Send files between devices"],
  ["Sunshine", "https://docs.lizardbyte.dev/projects/sunshine/", "Game-stream host behind Moonlight"],
  ["Moonlight", "https://moonlight-stream.org", "Low-latency desktop streaming clients"],
  ["Moonlight Web", "https://github.com/MrCreativ3001/moonlight-web-stream", "Moonlight in the browser"],
  ["code-server", "https://coder.com/docs/code-server", "VS Code in the browser"],
  ["ttyd", "https://github.com/tsl0922/ttyd", "Terminal in the browser"],
  ["tmux", "https://github.com/tmux/tmux/wiki", "Sessions that survive disconnects"],
  ["Hyprland", "https://wiki.hypr.land", "The compositor this all runs on"],
];

export function Docs() {
  return (
    <section>
      <SectionHead id="guides" title="Guides and tools" />
      <div className="grid docs">
        {DOCS.map(([title, href, desc]) => (
          <a key={title} className="card doc" href={href} target="_blank" rel="noreferrer">
            <span className="card-head"><span className="card-title">{title}</span><span className="arrow">↗</span></span>
            <span className="card-desc">{desc}</span>
          </a>
        ))}
      </div>
    </section>
  );
}
