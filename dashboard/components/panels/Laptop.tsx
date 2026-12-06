"use client";

// The laptop's own hardware: camera, microphone, speakers and screen.
// The API side is share/dashboard-api/laptop.py (routes in server.py):
//
//   GET  /api/laptop                         status of all four, and the use log
//   GET  /api/laptop/camera/stream           the webcam (MJPEG), while this page shows it
//   POST /api/laptop/camera/mode             {mode: "normal" | "night"}
//   GET  /api/laptop/mic/stream              the microphone (MP3), while this page plays it
//   POST /api/laptop/speakers/talk           a recorded clip         /play-file  a sound file
//   POST /api/laptop/speakers/say            {text}                  /play-url   {url}
//   POST /api/laptop/speakers/stop                                   /volume     {volume: 0..1}
//   POST /api/laptop/screen/brightness       {percent: 0..100}
//   POST /api/laptop/screen/light            {on: true | false}      solid white screen, lights the room
//
// While the camera or mic is live, the laptop shows a red notice, and streams stop after 10 minutes.

import { useEffect, useRef, useState } from "react";
import { SectionHead } from "@/components/ui";
import { fmt } from "@/lib/api";

type Use = { t: number; who: string; what: string; detail?: string; seconds?: number };
type LaptopStatus = {
  camera: { present: boolean; mode: "normal" | "night" | null; lid: string; live: boolean };
  mic: { live: boolean };
  speakers: { volume: number | null; muted: boolean; playing: boolean };
  screen: { brightness: number | null; display: boolean; locked: boolean; light: boolean };
  max_stream_seconds: number;
  log: Use[];
};

/** POST to /api/laptop/<path>; throws with the API's error message on failure. */
async function send(path: string, body: BodyInit = "{}", contentType = "application/json", headers: Record<string, string> = {}) {
  const r = await fetch(`/api/laptop/${path}`, {
    method: "POST", headers: { "X-Dashboard": "1", "Content-Type": contentType, ...headers }, body,
  });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error ?? `HTTP ${r.status}`);
  return j;
}
const json = (value: object) => JSON.stringify(value);
/** "45 s" under a minute, otherwise the usual "3m" / "1h 5m". */
const howLong = (seconds: number) => (seconds < 60 ? `${Math.round(seconds)} s` : fmt.duration(seconds));

export function Laptop() {
  const [status, setStatus] = useState<LaptopStatus | null>(null);
  const [message, setMessage] = useState("");

  const load = async () => {
    try { const r = await fetch("/api/laptop", { cache: "no-store" }); if (r.ok) setStatus(await r.json()); } catch {}
  };
  useEffect(() => { load(); const t = setInterval(load, 5000); return () => clearInterval(t); }, []);

  /** Run an action, then show its result (or error) under the panel and refresh. */
  const act = async (done: string, action: () => Promise<unknown>) => {
    setMessage("");
    try { await action(); setMessage(done); } catch (e) { setMessage(`Failed: ${(e as Error).message}`); }
    load();
  };

  const minutes = Math.round((status?.max_stream_seconds ?? 600) / 60);
  return (
    <section>
      <SectionHead id="laptop" title="Laptop" hint={`camera, microphone, speakers and screen · streams stop after ${minutes} min`} />
      <div className="grid g-two-even">
        <CameraCard status={status} act={act} setMessage={setMessage} />
        <ScreenCard status={status} act={act} />
        <MicrophoneCard status={status} />
        <SpeakersCard status={status} act={act} setMessage={setMessage} />
      </div>
      {message && <div className="meta" style={{ marginTop: 8 }}>{message}</div>}
      <UseLog uses={status?.log ?? []} />
    </section>
  );
}

type Act = (done: string, action: () => Promise<unknown>) => void;

/* ------------------------------------------------------------------ camera */

function CameraCard({ status, act, setMessage }: { status: LaptopStatus | null; act: Act; setMessage: (m: string) => void }) {
  // 0 = off; otherwise when it started. A new value gives a new stream address, and the
  // address must stay the same between re-renders (the panel refreshes every 5 s).
  const [watching, setWatching] = useState(0);
  const camera = status?.camera;
  const night = camera?.mode === "night";
  return (
    <div className="card">
      <div className="card-head">
        <span className="card-title"><span className={`dot ${camera?.live ? "warn" : ""}`} />Camera</span>
        <span className="btns">
          <button className={`btn ${night ? "primary" : ""}`} disabled={!camera?.present}
                  title="Brighter picture in a dim room (more gain and gamma, so more grain)"
                  onClick={() => act(night ? "Normal picture" : "Low light on", () => send("camera/mode", json({ mode: night ? "normal" : "night" })))}>
            Low light</button>
          <button className={`btn ${watching ? "primary" : ""}`} disabled={!camera?.present}
                  onClick={() => setWatching(watching ? 0 : Date.now())}>{watching ? "Stop" : "Watch"}</button>
        </span>
      </div>
      {camera?.lid === "closed" && <div className="meta">The lid is closed, so the camera sees nothing.</div>}
      {watching > 0 ? (
        <>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={`/api/laptop/camera/stream?t=${watching}`} alt="Laptop camera" className="laptop-video"
               onError={() => { setWatching(0); setMessage("The camera stream stopped (time limit, or the camera is in use)."); }} />
          {!night && !status?.screen.light && <div className="meta">Picture black? The room is dark: turn on the screen Light, or Low light.</div>}
        </>
      ) : <div className="card-desc">Nothing streams until you press Watch. Closing the page stops it.</div>}
    </div>
  );
}

/* ------------------------------------------------------------------ screen */

function ScreenCard({ status, act }: { status: LaptopStatus | null; act: Act }) {
  const screen = status?.screen;
  const setPercent = (percent: number) => act(`Brightness ${percent}%`, () => send("screen/brightness", json({ percent })));
  return (
    <div className="card">
      <div className="card-head">
        <span className="card-title">
          <span className={`dot ${screen?.light ? "warn" : screen?.display ? "ok" : ""}`} />Screen
          <span className="meta">{screen ? `${screen.display ? `on, ${screen.brightness ?? "?"}%` : "off"}${screen.locked ? " · locked" : ""}` : "…"}</span>
        </span>
        <span className="btns">
          <button className="btn" onClick={() => setPercent(10)}>Low</button>
          <button className="btn" onClick={() => setPercent(100)}>High</button>
          <button className={`btn ${screen?.light ? "primary" : ""}`}
                  onClick={() => act(screen?.light ? "Light off" : "Light on", () => send("screen/light", json({ on: !screen?.light })))}>
            {screen?.light ? "Light off" : "Light"}</button>
        </span>
      </div>
      <input type="range" min={0} max={100} aria-label="Screen brightness"
             key={`brightness-${screen?.brightness ?? "none"}`} defaultValue={screen?.brightness ?? 0}
             onPointerUp={(e) => setPercent(Number((e.target as HTMLInputElement).value))} />
      <div className="card-desc">
        <b>Light</b> turns the whole screen white at full brightness, so the camera can see in a dark room.
        Turning it off puts the screen back as it was. A locked laptop stays locked.
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ microphone */

function MicrophoneCard({ status }: { status: LaptopStatus | null }) {
  const [listening, setListening] = useState(0);   // 0 = off; otherwise when it started
  return (
    <div className="card">
      <div className="card-head">
        <span className="card-title"><span className={`dot ${status?.mic.live ? "warn" : ""}`} />Microphone</span>
        <button className={`btn ${listening ? "primary" : ""}`} onClick={() => setListening(listening ? 0 : Date.now())}>
          {listening ? "Stop" : "Listen"}</button>
      </div>
      {listening > 0
        ? <audio src={`/api/laptop/mic/stream?t=${listening}`} autoPlay controls className="laptop-audio" onEnded={() => setListening(0)} />
        : <div className="card-desc">Hear the room, a few seconds behind. Nothing streams until you press Listen.</div>}
    </div>
  );
}

/* ------------------------------------------------------------------ speakers */

function SpeakersCard({ status, act, setMessage }: { status: LaptopStatus | null; act: Act; setMessage: (m: string) => void }) {
  const [text, setText] = useState("");
  const [url, setUrl] = useState("");
  const [talking, setTalking] = useState(false);
  const recorder = useRef<MediaRecorder | null>(null);
  const speakers = status?.speakers;

  // Hold to talk: record this device's mic while the button is held; send the clip when it is let go.
  const startTalking = async () => {
    try {
      const mic = await navigator.mediaDevices.getUserMedia({ audio: true });
      const rec = new MediaRecorder(mic);
      const chunks: Blob[] = [];
      rec.ondataavailable = (e) => chunks.push(e.data);
      rec.onstop = () => {
        mic.getTracks().forEach((t) => t.stop());
        const clip = new Blob(chunks, { type: rec.mimeType || "audio/webm" });
        if (clip.size) act("Played on the speakers", () => send("speakers/talk", clip, clip.type.split(";")[0]));
      };
      rec.start();
      recorder.current = rec;
      setTalking(true);
    } catch (e) {
      setMessage(`Microphone not available: ${(e as Error).message}`);
    }
  };
  const stopTalking = () => { recorder.current?.stop(); recorder.current = null; setTalking(false); };

  return (
    <div className="card">
      <div className="card-head">
        <span className="card-title"><span className={`dot ${speakers?.playing ? "ok" : ""}`} />Speakers</span>
        <button className="btn danger" disabled={!speakers?.playing} onClick={() => act("Stopped", () => send("speakers/stop"))}>Stop sound</button>
      </div>
      <button className={`btn ${talking ? "primary" : ""}`} style={{ justifyContent: "center", touchAction: "none" }}
              onPointerDown={startTalking} onPointerUp={stopTalking} onPointerLeave={() => talking && stopTalking()}>
        {talking ? "Recording… let go to send" : "Hold to talk"}
      </button>
      <form className="btns" onSubmit={(e) => { e.preventDefault(); act("Said it", () => send("speakers/say", json({ text }))); setText(""); }}>
        <input className="input" placeholder="Type something to say out loud" value={text} maxLength={500}
               onChange={(e) => setText(e.target.value)} aria-label="Text to say" />
        <button className="btn" type="submit" disabled={!text.trim()}>Say</button>
      </form>
      <form className="btns" onSubmit={(e) => { e.preventDefault(); act("Playing", () => send("speakers/play-url", json({ url }))); }}>
        <input className="input mono" placeholder="https://… sound file or radio stream" value={url}
               onChange={(e) => setUrl(e.target.value)} aria-label="Sound address" />
        <button className="btn" type="submit" disabled={!url.trim()}>Play</button>
      </form>
      <label className="btn" style={{ justifyContent: "center" }}>
        Play a file from this device
        <input type="file" accept="audio/*,video/*" hidden onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) act(`Playing ${file.name}`, () => send("speakers/play-file", file, file.type || "audio/mpeg", { "X-File-Name": encodeURIComponent(file.name) }));
          e.target.value = "";
        }} />
      </label>
      <label className="btns meta" style={{ alignItems: "center" }}>
        Volume
        <input type="range" min={0} max={100} style={{ flex: 1 }}
               key={`volume-${speakers?.volume ?? "none"}`} defaultValue={Math.round((speakers?.volume ?? 0) * 100)}
               onPointerUp={(e) => act("Volume set", () => send("speakers/volume", json({ volume: Number((e.target as HTMLInputElement).value) / 100 })))} />
        <span className="mono">{speakers?.volume != null ? `${Math.round(speakers.volume * 100)}%` : "–"}{speakers?.muted ? " muted" : ""}</span>
      </label>
    </div>
  );
}

/* ------------------------------------------------------------------ use log */

function UseLog({ uses }: { uses: Use[] }) {
  return (
    <div className="card flush" style={{ marginTop: 12 }}>
      <div className="list">
        {uses.length ? uses.map((u, i) => (
          <div className="list-row" key={i}>
            <span>{u.what}{u.seconds != null ? ` for ${howLong(u.seconds)}` : ""}
              {u.detail ? <span className="meta"> · {u.detail}</span> : null}</span>
            <span className="meta">{fmt.ago(u.t)}</span>
          </div>
        )) : <div className="list-row meta">No use yet. Every watch, listen, talk, play and light is listed here.</div>}
      </div>
    </div>
  );
}
