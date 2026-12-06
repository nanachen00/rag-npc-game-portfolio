"use client";

import { useCallback, useEffect, useRef, useState } from "react";

type OpeningLine = { speaker: "主角" | "艾倫"; text: string };

// 新遊戲第一幕場景卡之後的開場對話。艾倫只以主角腦中的聲音出現，
// 只暗示主角來歷與任務，不提前說破真相 A／B／C。
export const OPENING_LINES: OpeningLine[] = [
  { speaker: "主角", text: "……這裡……是哪裡？" },
  { speaker: "艾倫", text: "你終於醒了。身體有哪裡不舒服嗎？" },
  { speaker: "主角", text: "？？？！！！你是誰？聲音是從哪裡來的？" },
  { speaker: "艾倫", text: "忘了自我介紹，我是艾倫，負責支援你這次行動。我的聲音只有你聽得見，有任何疑問都可以問我。" },
  { speaker: "主角", text: "行動？還有……為什麼我對你一點印象都沒有？" },
  { speaker: "艾倫", text: "你來到這裡的過程中，部分記憶被暫時封存了，這是為了讓你更快適應。等任務結束，它們就會回來。" },
  { speaker: "艾倫", text: "這裡是鳴霖。命脈之泉最近出現了異象，我們的任務，是沿路收集這些異象的資料，找出源頭。" },
  { speaker: "主角", text: "憑什麼我要相信你？" },
  { speaker: "艾倫", text: "你當然可以不相信我。但現在看起來，你也沒有更好的選擇，不是嗎？" },
  { speaker: "主角", text: "……" },
  { speaker: "艾倫", text: "前面有人來了。先跟他談談吧。" },
];

type Props = { onComplete: () => void; replay?: boolean };

export default function OpeningDialogue({ onComplete, replay = false }: Props) {
  const [index, setIndex] = useState(0);
  const skipRef = useRef<HTMLButtonElement>(null);
  const nextRef = useRef<HTMLButtonElement>(null);
  const line = OPENING_LINES[index];
  const isLast = index === OPENING_LINES.length - 1;

  const advance = useCallback(() => {
    if (isLast) onComplete();
    else setIndex(current => Math.min(current + 1, OPENING_LINES.length - 1));
  }, [isLast, onComplete]);

  useEffect(() => {
    nextRef.current?.focus();
  }, []);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === "Tab") {
        const first = skipRef.current;
        const last = nextRef.current;
        if (event.shiftKey ? document.activeElement !== last : document.activeElement !== first) {
          event.preventDefault();
          (event.shiftKey ? last : first)?.focus();
        }
        return;
      }
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        event.stopImmediatePropagation();
        if (event.repeat) return;
        // Handle button activation here too, so one keypress cannot also advance the panel.
        if (document.activeElement === skipRef.current) onComplete();
        else advance();
      } else if (event.key === "Escape") {
        event.preventDefault();
        event.stopImmediatePropagation();
        onComplete();
      }
    }
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, [advance, onComplete]);

  return (
    <section className="opening-overlay" role="dialog" aria-modal="true" aria-label={replay ? "重看艾倫開場" : "開場對話"}>
      <p className="opening-location">{replay ? "開場回顧" : "序章"} · 鳴霖邊界</p>
      <div className="dialogue-panel is-open is-landmark opening-dialogue">
        <div className="dialogue-main">
          <div className="dialogue-heading">
            <div><h1>{line.speaker === "艾倫" ? "視網膜連線" : "你"}</h1></div>
            <button ref={skipRef} type="button" className="close-dialogue opening-skip" onClick={onComplete} aria-label={replay ? "結束重看" : "略過開場對話"}>{replay ? "結束重看" : "略過"} ›</button>
          </div>
          <div className="dialogue-history" aria-live="polite" aria-atomic="true" onClick={advance}>
            {line.speaker === "艾倫"
              ? <p className="line-npc"><span>艾倫：</span>{line.text}</p>
              : <p className="line-player">{line.text}</p>}
          </div>
          <div className="opening-actions">
            <p className="dialogue-next">點文字或按 Enter 繼續 · Esc {replay ? "返回遊戲" : "略過"}</p>
            <button ref={nextRef} type="button" className="opening-next" onClick={advance}>{isLast ? (replay ? "回到遊戲" : "開始探索") : "下一句"}<span aria-hidden="true"> ›</span></button>
          </div>
        </div>
      </div>
    </section>
  );
}
