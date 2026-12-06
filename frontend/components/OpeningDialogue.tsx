"use client";

import { useCallback, useEffect, useState } from "react";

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

type Props = { onComplete: () => void };

export default function OpeningDialogue({ onComplete }: Props) {
  const [index, setIndex] = useState(0);
  const line = OPENING_LINES[index];
  const isLast = index === OPENING_LINES.length - 1;

  const advance = useCallback(() => {
    if (isLast) onComplete();
    else setIndex(current => current + 1);
  }, [isLast, onComplete]);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        advance();
      } else if (event.key === "Escape") {
        onComplete();
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [advance, onComplete]);

  return (
    <section className="dialogue-panel is-open is-landmark opening-dialogue" aria-label="開場對話" onClick={advance}>
      <div className="dialogue-main">
        <div className="dialogue-heading">
          <div><h1>{line.speaker === "艾倫" ? "視網膜連線" : "你"}</h1></div>
          <button type="button" className="close-dialogue opening-skip" onClick={(event) => { event.stopPropagation(); onComplete(); }} aria-label="跳過開場對話">跳過 ›</button>
        </div>
        <div className="dialogue-history" aria-live="polite">
          {line.speaker === "艾倫"
            ? <p className="line-npc"><span>艾倫：</span>{line.text}</p>
            : <p className="line-player">{line.text}</p>}
        </div>
        <p className="dialogue-next">{isLast ? "點一下開始探索" : "點一下或按 Enter 繼續"}</p>
      </div>
    </section>
  );
}
