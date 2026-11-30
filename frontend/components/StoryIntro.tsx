"use client";

import Image from "next/image";
import { useCallback, useEffect, useState } from "react";
import styles from "./StoryIntro.module.css";

const SLIDE_DURATION_MS = 5000;

const slides = [
  {
    eyebrow: "序章 · 屏障裂隙",
    title: "來歷不明的旅人",
    body: "你身上留著屏障裂隙的異常痕跡。來到鳴霖後，發現裂隙正在擴大，命脈之泉與各地也接連出現異象。",
    image: "/game/forest-eye-backdrop.png",
    alt: "薄霧籠罩、出現異象的古老森林",
  },
  {
    eyebrow: "序章 · 踏上調查",
    title: "追查異象與自身來歷",
    body: "跟著安德烈調查，與維達利亞及各地人物交談、走訪場景、收集線索。你的選擇會影響彼此關係，也會決定這個世界的未來。",
    image: "/game/scenes/minglin-life-spring-v1.png",
    alt: "森林深處出現異象的命脈之泉",
  },
  {
    eyebrow: "序章 · 從鳴霖開始",
    title: "先與安德烈交談",
    body: "和安德烈交談後，沿前方道路走向議會庭，再與維達利亞會面。按下「開始探索」後，第一次遊玩會先看到操作指南。",
    image: "/game/forest-council.png",
    alt: "鳴霖古林中的議會庭",
  },
] as const;

type Props = {
  onComplete: () => void;
};

export default function StoryIntro({ onComplete }: Props) {
  const [activeIndex, setActiveIndex] = useState(0);
  const slide = slides[activeIndex];
  const isLast = activeIndex === slides.length - 1;

  const advance = useCallback(() => {
    if (isLast) {
      onComplete();
      return;
    }
    setActiveIndex((index) => index + 1);
  }, [isLast, onComplete]);

  useEffect(() => {
    if (isLast) return;
    const timer = window.setTimeout(advance, SLIDE_DURATION_MS);
    return () => window.clearTimeout(timer);
  }, [advance, isLast]);

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if (["ArrowRight", "Enter", " "].includes(event.key)) {
        event.preventDefault();
        advance();
      } else if (event.key === "ArrowLeft") {
        event.preventDefault();
        setActiveIndex((index) => Math.max(0, index - 1));
      } else if (event.key === "Escape") {
        event.preventDefault();
        onComplete();
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [advance, onComplete]);

  function handleStageClick(event: React.MouseEvent<HTMLElement>) {
    if ((event.target as HTMLElement).closest("button")) return;
    advance();
  }

  return (
    <section
      className={styles.intro}
      role="dialog"
      aria-modal="true"
      aria-label="遊戲序章"
      onClick={handleStageClick}
    >
      <div key={slide.image} className={styles.visual} aria-hidden="true">
        <Image src={slide.image} alt="" fill priority sizes="100vw" />
      </div>
      <div className={styles.shade} aria-hidden="true" />
      <div className={styles.grain} aria-hidden="true" />

      <button type="button" className={styles.skip} onClick={onComplete}>
        略過序章
      </button>

      <div className={styles.content} aria-live="polite">
        <p className={styles.eyebrow}>{slide.eyebrow}</p>
        <h1>{slide.title}</h1>
        <p className={styles.body}>{slide.body}</p>

        <div className={styles.controls}>
          <nav className={styles.dots} aria-label="序章頁面">
            {slides.map((item, index) => (
              <button
                key={item.title}
                type="button"
                className={index === activeIndex ? styles.activeDot : ""}
                onClick={() => setActiveIndex(index)}
                aria-label={`前往第 ${index + 1} 幕：${item.title}`}
                aria-current={index === activeIndex ? "step" : undefined}
              />
            ))}
          </nav>
          <button type="button" className={styles.next} onClick={advance}>
            {isLast ? "開始探索" : "下一幕"}<span aria-hidden="true"> →</span>
          </button>
        </div>
      </div>

      <div className={styles.timeline} aria-hidden="true">
        <span key={activeIndex} />
      </div>
      <p className={styles.hint}>{isLast ? "按「開始探索」進入遊戲" : "點擊畫面前進 · 序章約 10 秒"}</p>
    </section>
  );
}
