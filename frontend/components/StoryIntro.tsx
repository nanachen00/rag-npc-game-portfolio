"use client";

import Image from "next/image";
import { useCallback, useEffect, useState } from "react";
import styles from "./StoryIntro.module.css";

const SLIDE_DURATION_MS = 6500;

const slides = [
  {
    eyebrow: "序章 · 三個地方",
    title: "同一個世界，不同的生命",
    body: "鳴霖的精靈守護長久的生命，烈燚原的人相信輪迴，流塵谷的居民努力留下名字。三地對生死有不同答案。",
    image: "/game/world-route-map-v1.png",
    alt: "鳴霖、烈燚原與流塵谷的旅途地圖",
  },
  {
    eyebrow: "序章 · 屏障裂隙",
    title: "你在異象中醒來",
    body: "你不記得自己如何來到這裡。邊界的裂隙正在擴大，命脈之泉也出現異常；耳邊的艾倫要你沿路收集線索。",
    image: "/game/forest-eye-backdrop.png",
    alt: "薄霧籠罩、出現異象的古老森林",
  },
  {
    eyebrow: "序章 · 踏上調查",
    title: "先找證據，再決定相信誰",
    body: "從命脈之泉與符石林開始，線索會帶你走向其他地區。交談、調查與選擇都會留下結果；你也會逐步查明自己的來歷。",
    image: "/game/scenes/minglin-life-spring-v1.png",
    alt: "森林深處出現異象的命脈之泉",
  },
  {
    eyebrow: "序章 · 從鳴霖開始",
    title: "先與安德烈交談",
    body: "沿路走向議會庭，再找維達利亞接下調查。之後按 M 看旅途地圖與可前往的地方；取得的線索和道具都在 J 手記。",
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
      <p className={styles.hint}>{isLast ? "按「開始探索」進入遊戲" : "點擊畫面前進 · 可隨時略過"}</p>
    </section>
  );
}
