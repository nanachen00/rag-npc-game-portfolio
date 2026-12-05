"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { CHARACTER_VOICE_PROFILES, selectCharacterVoice, type CharacterVoiceId } from "./character-voice";

export type VoiceLine = { npcId: CharacterVoiceId; text: string };
const PREFERENCE = "character-speech-enabled";

export function useCharacterSpeech() {
  const [enabled, setEnabled] = useState(true);
  const [available, setAvailability] = useState<boolean | null>(null);
  const [speaking, setSpeaking] = useState(false);
  const [error, setError] = useState("");
  // Keep a strong reference until the browser finishes the utterance.
  const utteranceRef = useRef<SpeechSynthesisUtterance | null>(null);
  const voicesRef = useRef<SpeechSynthesisVoice[]>([]);
  const queue = useRef<VoiceLine[]>([]);
  const revision = useRef(0);
  // Keep async replies and in-flight audio in sync with the latest setting.
  const enabledRef = useRef(false);
  const availableRef = useRef(false);

  const prime = useCallback(() => {
    if (enabledRef.current && availableRef.current && window.speechSynthesis.paused) {
      window.speechSynthesis.resume();
    }
  }, []);

  const stop = useCallback(() => {
    revision.current++;
    queue.current = [];
    const utterance = utteranceRef.current;
    utteranceRef.current = null;
    if (utterance) { utterance.onend = null; utterance.onerror = null; }
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    setSpeaking(false);
    setError("");
  }, []);

  const toggle = useCallback(() => {
    if (!availableRef.current) return;
    const next = !enabledRef.current;
    enabledRef.current = next;
    setEnabled(next);
    try { localStorage.setItem(PREFERENCE, next ? "on" : "off"); } catch { /* Optional preference. */ }
    stop();
    if (next) prime();
  }, [stop, prime]);

  const playNext = useCallback(function playNextLine() {
    if (utteranceRef.current || !enabledRef.current || !availableRef.current) return;
    const line = queue.current.shift();
    if (!line) { setSpeaking(false); return; }

    const profile = CHARACTER_VOICE_PROFILES[line.npcId];
    const utterance = new SpeechSynthesisUtterance(line.text);
    const voice = selectCharacterVoice(voicesRef.current, line.npcId);
    if (voice) utterance.voice = voice;
    utterance.lang = profile.lang;
    utterance.rate = profile.rate;
    utterance.pitch = profile.pitch;
    utterance.volume = profile.volume;
    utteranceRef.current = utterance;
    setSpeaking(true);
    setError("");

    const failed = (reason?: string) => {
      if (utteranceRef.current !== utterance) return;
      utteranceRef.current = null;
      queue.current = [];
      setSpeaking(false);
      if (reason === "canceled" || reason === "interrupted") return;
      setError(reason === "not-allowed"
        ? "瀏覽器尚未允許自動語音，請按喇叭播放一次。"
        : "瀏覽器語音暫時無法播放，請確認裝置已安裝中文語音。文字回覆已保留。");
    };
    utterance.onend = () => {
      if (utteranceRef.current !== utterance) return;
      utteranceRef.current = null;
      playNextLine();
    };
    utterance.onerror = event => failed(event.error);
    try {
      window.speechSynthesis.resume();
      window.speechSynthesis.speak(utterance);
    } catch { failed(); }
  }, []);

  const enqueue = useCallback((lines: VoiceLine[]) => {
    if (!enabledRef.current || !availableRef.current) return;
    // Short, sentence-aligned utterances avoid browser limits on long replies.
    // Use only the device/browser speech engine; never request paid API audio.
    for (const line of lines) {
      for (const sentence of line.text.trim().split(/(?<=[。！？!?；;\n])/u)) {
        const chars = Array.from(sentence);
        for (let i = 0; i < chars.length; i += 120) queue.current.push({ npcId: line.npcId, text: chars.slice(i, i + 120).join("") });
      }
    }
    playNext();
  }, [playNext]);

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
    const supported = "speechSynthesis" in window && typeof SpeechSynthesisUtterance !== "undefined";
    availableRef.current = supported;
    setAvailability(supported);
    if (!supported) return;
    const synthesis = window.speechSynthesis;
    const refreshVoices = () => { voicesRef.current = synthesis.getVoices(); };
    refreshVoices();
    synthesis.addEventListener("voiceschanged", refreshVoices);
    window.addEventListener("pointerdown", prime);
    window.addEventListener("keydown", prime);
    return () => {
      window.removeEventListener("pointerdown", prime);
      window.removeEventListener("keydown", prime);
      synthesis.removeEventListener("voiceschanged", refreshVoices);
      revision.current++;
      availableRef.current = false;
      queue.current = [];
      const utterance = utteranceRef.current;
      utteranceRef.current = null;
      if (utterance) { utterance.onend = null; utterance.onerror = null; }
      synthesis.cancel();
    };
  }, [prime]);

  return { enabled, available, canPlay: enabled && available === true, toggle, speaking, error, stop, speak, enqueue, prepare };
}
