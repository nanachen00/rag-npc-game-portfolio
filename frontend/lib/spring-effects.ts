import type Phaser from "phaser";

/** Water-space decoration only. All discoveries still come from the backend. */
export function addSpringEffects(scene: Phaser.Scene) {
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const waterDepth = 2;
  scene.add.ellipse(785, 424, 320, 92, 0x1b302a, 0.1).setDepth(waterDepth);
  for (let i = 0; i < 48; i++) {
    const phase = ((i * 37) % 101) / 101;
    const spread = Math.sin(i * 2.4) * 54;
    const x = 860 - phase * 155 + spread;
    const y = 475 - phase * 114 + Math.cos(i * 3.7) * 19;
    const size = 1.7 + (i % 4) * 0.65;
    const fleck = scene.add.polygon(x, y,
      [0, -size, size * 1.5, 0, size * 0.4, size, -size, size * 0.2],
      i % 11 === 0 ? 0x9a5031 : 0x26302b, 0.85).setDepth(waterDepth + 1);
    fleck.rotation = i * 1.3;
    if (!reducedMotion) scene.tweens.add({
      targets: fleck, x: x - 38, y: y - 24, rotation: fleck.rotation + 0.7,
      alpha: 0.15, duration: 7000 + i % 6 * 700, delay: i % 8 * 260,
      repeat: -1, ease: "Sine.easeInOut",
    });
  }

  const label = scene.add.text(700, 473, "逆流的灰燼", {
    color: "#ecddba", fontSize: "16px", fontFamily: "serif",
    backgroundColor: "#16231fe0", padding: { x: 12, y: 7 },
  }).setOrigin(0.5).setDepth(waterDepth + 2);
  const guide = scene.add.graphics().setDepth(waterDepth + 1);
  guide.lineStyle(1, 0xd4c89e, 0.55);
  guide.lineBetween(label.x + 10, label.y - 16, 725, 423);

  for (let i = 0; i < 3; i++) {
    const ripple = scene.add.ellipse(816, 418, 125 + i * 42, 28 + i * 12)
      .setStrokeStyle(1.3, 0xcefff3, reducedMotion ? 0.28 : 0.5).setDepth(waterDepth);
    if (!reducedMotion) scene.tweens.add({
      targets: ripple, scaleX: 1.45, scaleY: 1.45, alpha: 0,
      duration: 3400, delay: i * 1100, repeat: -1,
    });
  }

  const fracture = scene.add.graphics().setDepth(waterDepth + 2).setAlpha(0);
  fracture.lineStyle(2, 0xe3fff4, 0.7);
  fracture.beginPath();
  fracture.moveTo(768, 423);
  for (const [x, y] of [[790, 414], [805, 420], [824, 406], [840, 412], [863, 398]]) fracture.lineTo(x, y);
  fracture.strokePath();
  const pulseRing = scene.add.ellipse(816, 418, 90, 23)
    .setStrokeStyle(2, 0xe4fff6, 0.65).setDepth(waterDepth + 1).setAlpha(0);
  const pulse = () => {
    if (reducedMotion) return;
    scene.tweens.killTweensOf([fracture, pulseRing]);
    fracture.setAlpha(0.65);
    pulseRing.setAlpha(0.7).setScale(1);
    scene.tweens.add({ targets: fracture, alpha: 0, duration: 1200 });
    scene.tweens.add({ targets: pulseRing, alpha: 0, scaleX: 2.5, scaleY: 2.5, duration: 2100 });
  };
  window.addEventListener("minglin:spring-crack", pulse);
  scene.events.once("shutdown", () => window.removeEventListener("minglin:spring-crack", pulse));
}
