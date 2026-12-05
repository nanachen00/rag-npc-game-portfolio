"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { CharacterVoiceId } from "./character-voice";
import { ApiRequestError, requestAudio } from "./game-api";

export type VoiceLine = { npcId: CharacterVoiceId; text: string };
const PREFERENCE = "character-speech-enabled";

// Unlock the same audio element during a real click/key press, before a model
// reply arrives. This short, silent WAV does not call the speech service.
function silentWav() {
  const bytes = new Uint8Array(444);
  const view = new DataView(bytes.buffer);
  const text = (offset: number, value: string) => [...value].forEach((c, i) => { bytes[offset + i] = c.charCodeAt(0); });
  text(0, "RIFF"); view.setUint32(4, 436, true); text(8, "WAVEfmt ");
  view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
  view.setUint32(24, 8000, true); view.setUint32(28, 8000, true);
  view.setUint16(32, 1, true); view.setUint16(34, 8, true);
  text(36, "data"); view.setUint32(40, 400, true); bytes.fill(128, 44);
  return `data:audio/wav;base64,${btoa(String.fromCharCode(...bytes))}`;
}

export function useCharacterSpeech() {
  const [enabled, setEnabled] = useState(true);
  const [available, setAvailability] = useState<boolean | null>(null);
  const [speaking, setSpeaking] = useState(false);
  const [error, setError] = useState("");
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const controllerRef = useRef<AbortController | null>(null);
  const queue = useRef<VoiceLine[]>([]);
  const revision = useRef(0);
  const unlocked = useRef(false);
  // Keep async replies and in-flight audio in sync with the latest setting.
  const enabledRef = useRef(false);
  const availableRef = useRef(false);

  const getAudio = useCallback(() => {
    audioRef.current ??= new Audio();
    return audioRef.current;
  }, []);

  const prime = useCallback(() => {
    if (!enabledRef.current || !availableRef.current || unlocked.current || controllerRef.current || typeof Audio === "undefined") return;
    const audio = getAudio();
    audio.src = silentWav();
    void audio.play().then(() => { unlocked.current = true; }).catch(() => {});
  }, [getAudio]);

  const stop = useCallback(() => {
    revision.current++;
    queue.current = [];
    controllerRef.current?.abort();
    controllerRef.current = null;
    audioRef.current?.pause();
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    setSpeaking(false);
    setError("");
  }, []);

  const setAvailable = useCallback((value: boolean) => {
    availableRef.current = value;
    setAvailability(value);
    if (!value) stop();
  }, [stop]);

  const toggle = useCallback(() => {
    if (!availableRef.current) return;
    const next = !enabledRef.current;
    enabledRef.current = next;
    setEnabled(next);
    try { localStorage.setItem(PREFERENCE, next ? "on" : "off"); } catch { /* Optional preference. */ }
    stop();
    if (next) prime();
  }, [stop, prime]);

  const enqueue = useCallback((lines: VoiceLine[]) => {
    if (!enabledRef.current || !availableRef.current) return;
    // The API accepts 2,000 characters per request. Preserve all text and each
    // speaker's identity, including replies with several NPCs.
    for (const line of lines) {
      const chars = Array.from(line.text.trim());
      for (let i = 0; i < chars.length; i += 2000) queue.current.push({ npcId: line.npcId, text: chars.slice(i, i + 2000).join("") });
    }
    if (controllerRef.current || !queue.current.length) return;
    const controller = new AbortController();
    controllerRef.current = controller;
    setSpeaking(true);
    setError("");
    void (async () => {
      try {
        const audio = getAudio();
        while (queue.current.length && !controller.signal.aborted) {
          const line = queue.current.shift()!;
          const blob = await requestAudio("/api/voice/speech", {
            method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ npc_id: line.npcId, text: line.text }), signal: controller.signal,
          });
          if (controller.signal.aborted) return;
          const url = URL.createObjectURL(blob);
          try {
            audio.src = url;
            await new Promise<void>((resolve, reject) => {
              const cleanup = () => {
                audio.removeEventListener("ended", ended);
                audio.removeEventListener("error", failed);
                controller.signal.removeEventListener("abort", aborted);
              };
              const ended = () => { cleanup(); resolve(); };
              const failed = () => { cleanup(); reject(new Error("語音播放失敗，可按喇叭重播。")); };
              const aborted = () => { audio.pause(); cleanup(); reject(new DOMException("Cancelled", "AbortError")); };
              audio.addEventListener("ended", ended);
              audio.addEventListener("error", failed);
              controller.signal.addEventListener("abort", aborted, { once: true });
              void audio.play().catch(cause => { cleanup(); reject(cause); });
            });
          } finally {
            if (audio.src === url) { audio.pause(); audio.removeAttribute("src"); audio.load(); }
            URL.revokeObjectURL(url);
          }
        }
      } catch (cause) {
        if (!controller.signal.aborted) {
          queue.current = [];
          if (cause instanceof ApiRequestError && cause.code === "VOICE_NOT_CONFIGURED") {
            // Configuration can change after /capabilities was loaded. Treat
            // this as an unavailable optional feature, not a dialogue failure.
            setAvailable(false);
          } else setError(cause instanceof DOMException && cause.name === "NotAllowedError"
            ? "瀏覽器尚未允許自動語音，請按喇叭播放一次。"
            : "語音暫時無法播放，可按喇叭重試。文字回覆已保留。");
        }
      } finally {
        if (controllerRef.current === controller) { controllerRef.current = null; setSpeaking(false); }
      }
    })();
  }, [getAudio, setAvailable]);

  const prepare = useCallback(() => { stop(); prime(); return revision.current; }, [stop, prime]);
  const speak = useCallback((lines: VoiceLine[], expectedRevision?: number) => {
    if (expectedRevision !== undefined && expectedRevision !== revision.current) return;
    // A pending turn already called prepare(). Keep any new Alan transmission
    // in the same queue rather than interrupting it when the NPC reply arrives.
    if (expectedRevision === undefined) stop();
    enqueue(lines);
  }, [stop, enqueue]);

  useEffect(() => {
    let preference = true;
    try { preference = localStorage.getItem(PREFERENCE) !== "off"; } catch { /* Optional preference. */ }
    enabledRef.current = preference;
    setEnabled(preference);
    window.addEventListener("pointerdown", prime);
    window.addEventListener("keydown", prime);
    return () => {
      window.removeEventListener("pointerdown", prime);
      window.removeEventListener("keydown", prime);
      controllerRef.current?.abort(); controllerRef.current = null;
      queue.current = [];
      audioRef.current?.pause(); audioRef.current = null;
      unlocked.current = false;
    };
  }, [prime]);

  return { enabled, available, canPlay: enabled && available === true, toggle, setAvailable, speaking, error, stop, speak, enqueue, prepare };
}
