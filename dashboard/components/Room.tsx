"use client";

// The Room panel: see and hear the laptop's surroundings, and use its speakers.
// The API (share/dashboard-api/server.py, "room" section) does the work:
//   GET  /api/room            status, volume and the use log
//   GET  /api/room/camera     the webcam as MJPEG, while this page shows it
//   GET  /api/room/listen     the microphone as MP3, while this page plays it
//   POST /api/room/talk       a recorded clip, played on the speakers
//   POST /api/room/say        {text}, spoken by espeak-ng
//   POST /api/room/play-file  a sound file;  POST /api/room/play-url  {url}
//   POST /api/room/stop       stop everything that plays;  POST /api/room/volume  {volume: 0..1}
//   POST /api/room/camera-mode  {mode: "normal" | "night"}: night brightens a dim room
// While the camera or mic is live, the laptop shows a red notice, and streams stop after 10 minutes.

import { useEffect, useRef, useState } from "react";
import { fmt } from "@/lib/api";

type RoomLog = { t: number; who: string; what: string; detail?: string; seconds?: number };
type RoomStatus = {
  camera: boolean;
  camera_mode: "normal" | "night" | null;
  lid: string;
  live: { camera: number; mic: number };
  playing: boolean;
  volume: number | null;
  muted: boolean;
  max_seconds: number;
  log: RoomLog[];
};

const HEADERS = { "X-Dashboard": "1" };

async function post(path: string, body: BodyInit, contentType = "application/json", extra: Record<string, string> = {}) {
  const r = await fetch(`/api/room/${path}`, {
    method: "POST", headers: { ...HEADERS, "Content-Type": contentType, ...extra }, body,
  });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error ?? `HTTP ${r.status}`);
  return j;
}

export function Room() {
  const [status, setStatus] = useState<RoomStatus | null>(null);
  // 0 = off; otherwise the time it was started, which makes a fresh stream address
  const [watching, setWatching] = useState(0);
  const [listening, setListening] = useState(0);
  const [message, setMessage] = useState("");
  const [text, setText] = useState("");
  const [url, setUrl] = useState("");
  const [talking, setTalking] = useState(false);
  const recorder = useRef<MediaRecorder | null>(null);

  const load = async () => {
    try { const r = await fetch("/api/room", { cache: "no-store" }); if (r.ok) setStatus(await r.json()); } catch {}
  };
  useEffect(() => { load(); const t = setInterval(load, 5000); return () => clearInterval(t); }, []);

  // Run an action and show its result (or error) under the panel.
  const act = async (label: string, fn: () => Promise<unknown>) => {
    setMessage("");
    try { await fn(); setMessage(label); } catch (e) { setMessage(`Failed: ${(e as Error).message}`); }
    load();
  };

  // Hold to talk: record while the button is held, send the clip when it is let go.
  const startTalking = async () => {
    try {
      const mic = await navigator.mediaDevices.getUserMedia({ audio: true });
      const rec = new MediaRecorder(mic);
      const chunks: Blob[] = [];
      rec.ondataavailable = (e) => chunks.push(e.data);
      rec.onstop = () => {
        mic.getTracks().forEach((t) => t.stop());
        const clip = new Blob(chunks, { type: rec.mimeType || "audio/webm" });
        if (clip.size) act("Played on the speakers", () => post("talk", clip, clip.type.split(";")[0]));
      };
      rec.start();
      recorder.current = rec;
      setTalking(true);
    } catch (e) {
      setMessage(`Microphone not available: ${(e as Error).message}`);
    }
  };
  const stopTalking = () => {
    recorder.current?.stop();
    recorder.current = null;
    setTalking(false);
  };

  const live = status && (status.live.camera > 0 || status.live.mic > 0);
  const minutes = Math.round((status?.max_seconds ?? 600) / 60);

  return (
    <section>
      <div className="section-head" id="room">
        <h2>Room</h2>
        <span className="hint">camera, microphone and speakers of the laptop · streams stop after {minutes} min</span>
      </div>
      <div className="grid g-two">
        {/* Camera and microphone */}
        <div className="card">
          <div className="card-head">
            <span className="card-title">
              <span className={`dot ${live ? "warn" : ""}`} />
              {live ? "Live: the laptop shows a red notice" : "Camera and microphone"}
            </span>
            <span className="btns">
              <button className={`btn ${watching ? "primary" : ""}`} onClick={() => setWatching(watching ? 0 : Date.now())}
                      disabled={!status?.camera}>{watching ? "Stop watching" : "Watch"}</button>
              <button className={`btn ${status?.camera_mode === "night" ? "primary" : ""}`}
                      title="Brighten the picture in a dim room (more gain and gamma, so more grain)"
                      onClick={() => act(status?.camera_mode === "night" ? "Normal picture" : "Low light on",
                        () => post("camera-mode", JSON.stringify({ mode: status?.camera_mode === "night" ? "normal" : "night" })))}
                      disabled={!status?.camera}>Low light</button>
              <button className={`btn ${listening ? "primary" : ""}`} onClick={() => setListening(listening ? 0 : Date.now())}>
                {listening ? "Stop listening" : "Listen"}</button>
            </span>
          </div>
          {status?.lid === "closed" && <div className="meta">The lid is closed, so the camera sees nothing.</div>}
          {watching > 0 && status?.camera_mode === "normal" && (
            <div className="meta">Picture black? The room is dark: press Low light.</div>
          )}
          {watching && (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={`/api/room/camera?t=${watching}`} alt="Laptop camera" className="room-video"
                 onError={() => { setWatching(0); setMessage("The camera stream stopped (time limit, or it is in use)."); }} />
          )}
          {listening && (
            <audio src={`/api/room/listen?t=${listening}`} autoPlay controls className="room-audio"
                   onEnded={() => setListening(0)} />
          )}
          {!watching && !listening && (
            <div className="card-desc">Nothing streams until you press a button. Closing this page stops it.</div>
          )}
        </div>

        {/* Speakers */}
        <div className="card">
          <div className="card-head">
            <span className="card-title">Speakers</span>
            <button className="btn danger" onClick={() => act("Stopped", () => post("stop", "{}"))}
                    disabled={!status?.playing}>Stop sound</button>
          </div>
          <button className={`btn ${talking ? "primary" : ""}`} style={{ justifyContent: "center", touchAction: "none" }}
                  onPointerDown={startTalking} onPointerUp={stopTalking} onPointerLeave={() => talking && stopTalking()}>
            {talking ? "Recording… let go to send" : "Hold to talk"}
          </button>
          <form className="btns" onSubmit={(e) => { e.preventDefault(); act("Said it", () => post("say", JSON.stringify({ text }))).then(() => setText("")); }}>
            <input className="input" placeholder="Type something to say out loud" value={text} maxLength={500}
                   onChange={(e) => setText(e.target.value)} aria-label="Text to say" />
            <button className="btn" type="submit" disabled={!text.trim()}>Say</button>
          </form>
          <form className="btns" onSubmit={(e) => { e.preventDefault(); act("Playing", () => post("play-url", JSON.stringify({ url }))); }}>
            <input className="input mono" placeholder="https://… sound file or radio stream" value={url}
                   onChange={(e) => setUrl(e.target.value)} aria-label="Sound address" />
            <button className="btn" type="submit" disabled={!url.trim()}>Play</button>
          </form>
          <label className="btn" style={{ justifyContent: "center" }}>
            Play a file from this device
            <input type="file" accept="audio/*,video/*" hidden onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) act(`Playing ${f.name}`, () => post("play-file", f, f.type || "audio/mpeg", { "X-File-Name": encodeURIComponent(f.name) }));
              e.target.value = "";
            }} />
          </label>
          <label className="btns meta" style={{ alignItems: "center" }}>
            Volume
            <input type="range" min={0} max={100} style={{ flex: 1 }}
                   key={status?.volume ?? "none"} defaultValue={Math.round((status?.volume ?? 0) * 100)}
                   onPointerUp={(e) => act("Volume set", () => post("volume", JSON.stringify({ volume: Number((e.target as HTMLInputElement).value) / 100 })))} />
            <span className="mono">{status?.volume != null ? `${Math.round(status.volume * 100)}%` : "–"}{status?.muted ? " muted" : ""}</span>
          </label>
        </div>
      </div>

      {message && <div className="meta" style={{ marginTop: 8 }}>{message}</div>}

      {/* Who used what, newest first */}
      <div className="card flush" style={{ marginTop: 12 }}>
        <div className="list">
          {status?.log.length ? status.log.map((l, i) => (
            <div className="list-row" key={i}>
              <span>{l.what}{l.seconds != null ? ` for ${fmt.duration(l.seconds)}` : ""}
                {l.detail ? <span className="meta"> · {l.detail}</span> : null}</span>
              <span className="meta">{fmt.ago(l.t)}</span>
            </div>
          )) : <div className="list-row meta">No use yet. Every watch, listen, talk and play is listed here.</div>}
        </div>
      </div>
    </section>
  );
}
