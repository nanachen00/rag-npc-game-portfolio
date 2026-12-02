"use client";

import Image from "next/image";
import { useRef, useState } from "react";
import styles from "./StoryIntro.module.css";

type IntroPage = "start" | "world" | "map" | "play" | "ready";

const pages: { id: IntroPage; label: string }[] = [
  { id: "start", label: "開始" },
  { id: "world", label: "世界" },
  { id: "map", label: "地圖" },
  { id: "play", label: "玩法" },
  { id: "ready", label: "出發" },
];

const backdrops: Record<IntroPage, string> = {
  start: "/game/forest-eye-backdrop.png",
  world: "/game/scenes/minglin-life-spring-v1.png",
  map: "/game/world-route-map-v1.png",
  play: "/game/forest-council.png",
  ready: "/game/forest-eye-backdrop.png",
};

type Props = {
  onComplete: () => void;
  musicPlaying: boolean;
  onToggleMusic: () => void;
};

export default function StoryIntro({ onComplete, musicPlaying, onToggleMusic }: Props) {
  const [page, setPage] = useState<IntroPage>("start");
  const containerRef = useRef<HTMLElement>(null);

  function openPage(nextPage: IntroPage) {
    setPage(nextPage);
    containerRef.current?.scrollTo({ top: 0 });
  }

  return (
    <section ref={containerRef} className={styles.intro} role="dialog" aria-modal="true" aria-label="旅途前導">
      <div className={styles.backdrop} aria-hidden="true">
        <Image key={page} src={backdrops[page]} alt="" fill priority sizes="100vw" />
      </div>
      <div className={styles.veil} aria-hidden="true" />

      <div className={styles.shell}>
        <header className={styles.header}>
          <div className={styles.brand} aria-label="平衡議會・旅途前導">
            <span className={styles.brandMark} aria-hidden="true">✧</span>
            <span><strong>平衡議會</strong><small>旅途前導</small></span>
          </div>
          <nav className={styles.navigation} aria-label="前導頁面">
            {pages.map(item => (
              <button
                key={item.id}
                type="button"
                className={page === item.id ? styles.activeNav : ""}
                aria-current={page === item.id ? "page" : undefined}
                onClick={() => openPage(item.id)}
              >
                {item.label}
              </button>
            ))}
          </nav>
          <div className={styles.headerActions}>
            <button type="button" className={styles.musicButton} aria-pressed={musicPlaying} onClick={onToggleMusic}>
              ♫ 音樂：{musicPlaying ? "開" : "關"}
            </button>
            <button type="button" className={styles.skipButton} onClick={onComplete}>直接開始</button>
          </div>
        </header>

        <div className={styles.pageContent} aria-live="polite">
          {page === "start" && (
            <div className={`${styles.page} ${styles.startPage}`}>
              <div className={styles.startCopy}>
                <p className={styles.eyebrow}>序章 · 鳴霖邊界</p>
                <h1>裂縫之後，<br />你從哪裡來？</h1>
                <p className={styles.lead}>你在鳴霖邊界醒來，記憶一片空白。森林深處的泉水與邊界同時出現異常。你要沿著線索，找出異象的原因，也找回自己的來歷。</p>
                <div className={styles.actions}>
                  <button type="button" className={styles.primaryButton} onClick={onComplete}>開始旅程 <span aria-hidden="true">→</span></button>
                  <button type="button" className={styles.secondaryButton} onClick={() => openPage("world")}>認識這個世界</button>
                </div>
                <p className={styles.smallNote}>可以自由查看各頁；進入遊戲後也能從說明重看前導。</p>
              </div>
              <aside className={styles.dossier} aria-label="旅途卷宗">
                <p className={styles.caseLabel}>旅途卷宗 / 001</p>
                <h2>你的任務</h2>
                <p>與各地的人交談，走訪地點、收集線索。當說法不同時，由你決定下一步。</p>
                <div className={styles.caseFacts}>
                  <p><strong>故事起點</strong><span>鳴霖</span></p>
                  <p><strong>第一個要找的人</strong><span>安德烈</span></p>
                  <p><strong>第一件事</strong><span>告訴他你看見了什麼異常</span></p>
                </div>
              </aside>
            </div>
          )}

          {page === "world" && (
            <div className={`${styles.page} ${styles.standardPage}`}>
              <p className={styles.eyebrow}>世界概覽</p>
              <h1>同一個世界，三種看法</h1>
              <p className={styles.lead}>旅途中會遇見精靈、人與木乃伊。他們對生命、記憶和失去有不同看法；你會從各自的說法中拼出事件的全貌。</p>
              <div className={styles.regionGrid}>
                <article className={`${styles.regionCard} ${styles.forestRegion}`}>
                  <small>旅程起點 · 精靈</small><h2>鳴霖</h2>
                  <p>古林與命脈之泉所在之地。異象引導你從這裡查起。</p>
                </article>
                <article className={`${styles.regionCard} ${styles.fireRegion}`}>
                  <small>後續地區 · 人族</small><h2>烈燚原</h2>
                  <p>圍繞聖火生活的人們，對「重新開始」有自己的答案。</p>
                </article>
                <article className={`${styles.regionCard} ${styles.dustRegion}`}>
                  <small>後續地區 · 木乃伊</small><h2>流塵谷</h2>
                  <p>風沙覆蓋名字，仍有人努力記住過去。</p>
                </article>
              </div>
              <p className={styles.smallNote}>更多關於這個世界的事，會隨調查逐步揭露。</p>
              <button type="button" className={styles.secondaryButton} onClick={() => openPage("map")}>查看旅途地圖 <span aria-hidden="true">→</span></button>
            </div>
          )}

          {page === "map" && (
            <div className={`${styles.page} ${styles.standardPage}`}>
              <p className={styles.eyebrow}>旅途地圖</p>
              <h1>你從鳴霖開始</h1>
              <p className={styles.lead}>地圖會標示目前位置與已開放的路線。新的目的地隨調查逐步出現；現在只需要記住起點。</p>
              <div className={styles.mapLayout}>
                <div className={styles.mapArtwork}>
                  <Image src="/game/world-route-map-v1.png" alt="鳴霖、烈燚原與流塵谷的旅途地圖" fill sizes="(max-width: 800px) 100vw, 65vw" />
                  <span className={styles.mapCaption}>✦ 目前位置：鳴霖　／　第一站：與安德烈交談</span>
                </div>
                <div className={styles.mapStops}>
                  <div className={`${styles.mapStop} ${styles.currentStop}`}><strong>✦ 鳴霖</strong><span>起點。先認識安德烈，再追查森林的異象。</span></div>
                  <div className={styles.mapStop}><strong>烈燚原</strong><span>後續故事會帶你前往；目前尚未開放。</span></div>
                  <div className={styles.mapStop}><strong>流塵谷</strong><span>後續故事會帶你前往；目前尚未開放。</span></div>
                </div>
              </div>
              <button type="button" className={styles.secondaryButton} onClick={() => openPage("play")}>了解遊戲玩法 <span aria-hidden="true">→</span></button>
            </div>
          )}

          {page === "play" && (
            <div className={`${styles.page} ${styles.standardPage}`}>
              <p className={styles.eyebrow}>玩法指南</p>
              <h1>讓線索帶你往前走</h1>
              <p className={styles.lead}>你不需要先記住所有故事。每次只要做眼前的事，再用取得的資訊決定下一步。</p>
              <div className={styles.playLoop} aria-label="遊戲流程：交談、探索、記錄、選擇">
                <div><small>01</small><h2>交談</h2><p>聽角色怎麼描述異象。</p></div>
                <div><small>02</small><h2>探索</h2><p>到地圖上的地點調查。</p></div>
                <div><small>03</small><h2>記錄</h2><p>在手記回顧線索與道具。</p></div>
                <div><small>04</small><h2>選擇</h2><p>依證據決定要相信誰。</p></div>
              </div>
              <div className={styles.examples}>
                <div><strong>對話示意</strong><p>安德烈：「你在路上看見什麼異常嗎？」<br />你可以輸入：「我看見邊界有裂縫。」</p><small>對話可以自由輸入；重要劇情也會有可選行動。</small></div>
                <div><strong>調查示意</strong><p>發現泉水異常 → 記入手記 → 查看新開放的路線。</p><small>目前目標會顯示在遊戲畫面上。</small></div>
              </div>
              <button type="button" className={styles.secondaryButton} onClick={() => openPage("ready")}>查看出發準備 <span aria-hidden="true">→</span></button>
            </div>
          )}

          {page === "ready" && (
            <div className={`${styles.page} ${styles.standardPage}`}>
              <p className={styles.eyebrow}>出發準備</p>
              <h1>從安德烈開始</h1>
              <p className={styles.lead}>進入遊戲後，第一個場景是鳴霖。先和安德烈交談；對話後沿路前進，故事會引導你遇見下一個人。</p>
              <div className={styles.readyLayout}>
                <div className={styles.readyCard}>
                  <h2>你會用到的操作</h2>
                  <dl>
                    <div><dt>WASD / 點地面</dt><dd>移動</dd></div>
                    <div><dt>E / 點人物</dt><dd>靠近角色或地標後互動</dd></div>
                    <div><dt>M</dt><dd>查看旅途地圖</dd></div>
                    <div><dt>J</dt><dd>查看手記與線索</dd></div>
                    <div><dt>H</dt><dd>重新查看說明</dd></div>
                  </dl>
                  <p className={styles.mobileNote}>手機也可以點畫面移動與互動。</p>
                </div>
                <div className={`${styles.readyCard} ${styles.firstTask}`}>
                  <div className={styles.andrePortrait} aria-hidden="true"><Image src="/game/andre-cutout.png" alt="" fill sizes="(max-width: 640px) 50vw, 20vw" /></div>
                  <div className={styles.firstTaskCopy}>
                    <p className={styles.caseLabel}>第一個任務</p>
                    <h2>和安德烈交談</h2>
                    <p>告訴他你注意到的異常，再順著他的指引往前走。</p>
                    <p>迷路時看畫面上的「下一步」；你不用在一開始就知道所有答案。</p>
                    <button type="button" className={styles.primaryButton} onClick={onComplete}>開始探索 <span aria-hidden="true">→</span></button>
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>

        <footer className={styles.footer}>
          <span>進入遊戲前的介紹 · 頁面可自由切換</span>
          <span>按「開始探索」後，才進入鳴霖場景</span>
        </footer>
      </div>
    </section>
  );
}
