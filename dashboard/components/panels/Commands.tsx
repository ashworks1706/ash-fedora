"use client";

// Copy-paste commands for working with the laptop from another device.

import { SectionHead, Cmd } from "@/components/ui";
import { type Info } from "@/lib/api";

export function Commands({ info }: { info: Info | null }) {
  const user = info?.user || "user";
  const name = info?.hostname || "host";
  return (
    <section>
      <div className="grid g-two">
        <div>
          <SectionHead id="commands" title="Commands" hint="click to copy" />
          <div className="term">
            <div className="term-bar"><i /><i /><i /><span className="mono">from your Mac or iPhone</span></div>
            <Cmd text={`ssh -t ${user}@${name} t`} note="pick a tmux session" />
            <Cmd text={`scp FILE ${user}@${name}:~/Downloads/`} note="send a file" />
            <Cmd text={`scp ${user}@${name}:~/PATH ~/Desktop/`} note="fetch a file" />
            <Cmd text={`rsync -avz DIR/ ${user}@${name}:~/DIR/`} note="sync a folder" />
          </div>
          <div className="term" style={{ marginTop: 12 }}>
            <div className="term-bar"><i /><i /><i /><span className="mono">on the laptop</span></div>
            <Cmd text="demo 3000" note="public link for a dev server" />
            <Cmd text="t work" note="join or create a session" />
            <Cmd text="remote-off" note="turn all remote access off" />
            <Cmd text="remote-on" note="turn it back on" />
          </div>
        </div>
        <div>
          <SectionHead title="Files" />
          <div className="card">
            <p className="card-desc" style={{ margin: 0 }}>
              Share from iPhone or Mac → <b>Tailscale</b> → <b>{name}</b>. Files land in{" "}
              <span className="mono">~/Downloads</span>. Paste or drop images into the web terminal to
              hand them to Claude Code.
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
