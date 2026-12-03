"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { SpringSoundscape } from "./spring-soundscape";

type Options = { active: boolean; proximity: number; focused: boolean; speaking: boolean; paused: boolean };
const PREFERENCE = "spring-sound-enabled";

export function useSpringAudio(options: Options) {
  const [enabled, setEnabled] = useState(true);
  const [status, setStatus] = useState<"locked" | "playing" | "unavailable">("locked");
  const [cracking, setCracking] = useState(false);
  const [listening, setListening] = useState(false);
  const engine = useRef<SpringSoundscape | null>(null);
  const captionTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const current = useRef({ ...options, enabled });
  current.current = { ...options, enabled };

  const syncLevel = useCallback(() => {
    const state = current.current;
    engine.current?.setLevel(state.focused ? 1 : state.proximity, state.speaking,
      state.active && state.enabled && !state.paused && !document.hidden);
  }, []);

  const unlock = useCallback(async () => {
    if (!current.current.enabled || document.hidden) return;
    if (!("AudioContext" in window)) { setStatus("unavailable"); return; }
    try {
      engine.current ??= new SpringSoundscape();
      const audio = engine.current;
      await audio.context.resume();
      if (engine.current !== audio) return;
      setStatus(audio.context.state === "running" ? "playing" : "locked");
      syncLevel();
    } catch { setStatus("unavailable"); }
  }, [syncLevel]);

  const listen = useCallback((emphasize = true) => {
    const state = current.current;
    if (!state.active || state.paused || document.hidden) return;
    // Captions and ripples remain visible when muted; neither grants a clue.
    setCracking(true);
    setListening(emphasize && state.enabled && engine.current?.context.state === "running");
    window.dispatchEvent(new Event("minglin:spring-crack"));
    if (captionTimer.current) clearTimeout(captionTimer.current);
    captionTimer.current = setTimeout(() => { setCracking(false); setListening(false); }, 2600);
    if (state.enabled) {
      syncLevel();
      engine.current?.playCrack();
    }
  }, [syncLevel]);

  useEffect(() => {
    try { setEnabled(localStorage.getItem(PREFERENCE) !== "off"); } catch { /* Optional preference. */ }
    // Unlock on a real gesture, including the intro's start button. Arrival at
    // the spring can then play water without relying on browser autoplay.
    const gesture = () => { if (engine.current?.context.state !== "running") void unlock(); };
    const visibility = () => {
      syncLevel();
      if (document.hidden) {
        setCracking(false);
        setListening(false);
        void engine.current?.context.suspend().catch(() => {});
      } else if (engine.current) void unlock();
    };
    window.addEventListener("pointerdown", gesture);
    window.addEventListener("keydown", gesture);
    document.addEventListener("visibilitychange", visibility);
    return () => {
      window.removeEventListener("pointerdown", gesture);
      window.removeEventListener("keydown", gesture);
      document.removeEventListener("visibilitychange", visibility);
      if (captionTimer.current) clearTimeout(captionTimer.current);
      engine.current?.dispose();
      engine.current = null;
    };
  }, [unlock, syncLevel]);

  useEffect(() => {
    syncLevel();
  }, [options.active, options.proximity, options.focused, options.speaking, options.paused, enabled, syncLevel]);

  const nearby = options.active && !options.paused && (options.proximity >= 0.7 || options.focused);
  useEffect(() => {
    if (!nearby) { setCracking(false); setListening(false); return; }
    const first = setTimeout(() => listen(false), 1800);
    const repeating = setInterval(() => listen(false), 10500);
    return () => { clearTimeout(first); clearInterval(repeating); };
  }, [nearby, listen]);

  function toggle() {
    const next = !enabled || status !== "playing";
    current.current.enabled = next;
    setEnabled(next);
    try { localStorage.setItem(PREFERENCE, next ? "on" : "off"); } catch { /* Optional preference. */ }
    if (next) void unlock();
    else syncLevel();
  }

  return { enabled, status, cracking: nearby && cracking, listening: nearby && listening && enabled && status === "playing", toggle, listen };
}
