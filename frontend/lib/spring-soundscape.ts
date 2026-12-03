/** Original, procedural water and stone sounds; no network or model calls. */
export class SpringSoundscape {
  readonly context = new AudioContext();
  private readonly master = this.context.createGain();
  private readonly waterLevel = this.context.createGain();
  private readonly water = this.context.createBufferSource();
  private readonly crack: AudioBuffer;
  private readonly oneShots = new Set<AudioBufferSourceNode>();

  constructor() {
    const ctx = this.context;
    this.master.gain.value = 0;
    const filter = ctx.createBiquadFilter();
    filter.type = "lowpass";
    filter.frequency.value = 3600;
    const limiter = ctx.createDynamicsCompressor();
    limiter.threshold.value = -14;
    limiter.knee.value = 12;
    limiter.ratio.value = 6;
    this.master.connect(filter).connect(limiter).connect(ctx.destination);

    const seconds = 8;
    const buffer = ctx.createBuffer(2, ctx.sampleRate * seconds, ctx.sampleRate);
    for (let channel = 0; channel < 2; channel++) {
      const samples = buffer.getChannelData(channel);
      let smoothed = 0;
      for (let i = 0; i < samples.length; i++) {
        const noise = Math.random() * 2 - 1;
        smoothed = smoothed * 0.94 + noise * 0.06;
        const phase = i / samples.length * Math.PI * 2;
        samples[i] = (smoothed * 0.85 + noise * 0.055) *
          (0.8 + 0.12 * Math.sin(phase * 3 + channel) + 0.08 * Math.sin(phase * 7));
      }
      // Soft, falling water droplets, spread through the stream bed.
      for (let drop = 0; drop < 48; drop++) {
        const start = Math.floor((0.1 + Math.random() * 7.6) * ctx.sampleRate);
        const frequency = 450 + Math.random() * 1000;
        for (let j = 0; j < ctx.sampleRate * 0.1 && start + j < samples.length; j++) {
          const t = j / ctx.sampleRate;
          samples[start + j] += Math.sin(2 * Math.PI * (frequency * t - 1400 * t * t)) *
            (1 - Math.exp(-t * 900)) * Math.exp(-t * 60) * 0.065;
        }
      }
      // Taper the loop seam to prevent an eight-second click.
      for (let i = 0; i < 256; i++) {
        samples[i] *= i / 256;
        samples[samples.length - 1 - i] *= i / 256;
      }
    }
    this.water.buffer = buffer;
    this.water.loop = true;
    this.waterLevel.gain.value = 0;
    this.water.connect(this.waterLevel).connect(this.master);
    this.water.start();

    this.crack = ctx.createBuffer(1, Math.ceil(ctx.sampleRate * 1.7), ctx.sampleRate);
    const samples = this.crack.getChannelData(0);
    // A few short snaps with a low stone resonance and faint echoes.
    for (const [onset, strength] of [[0, 0.8], [0.17, 0.5], [0.46, 1], [0.57, 0.35]]) {
      const start = Math.floor(onset * ctx.sampleRate);
      for (let j = 0; j < ctx.sampleRate * 0.75; j++) {
        const t = j / ctx.sampleRate;
        const value = strength * (1 - Math.exp(-t * 1800)) * (
          (Math.random() * 2 - 1) * Math.exp(-t * 95) * 0.48 +
          Math.sin(t * Math.PI * 2 * 190) * Math.exp(-t * 15) * 0.18 +
          Math.sin(t * Math.PI * 2 * 1350) * Math.exp(-t * 55) * 0.09);
        for (const [delay, gain] of [[0, 1], [0.19, 0.22], [0.37, 0.1]]) {
          const index = start + j + Math.floor(delay * ctx.sampleRate);
          if (index < samples.length) samples[index] += value * gain;
        }
      }
    }
  }

  setLevel(proximity: number, ducked: boolean, audible: boolean) {
    const distanceGain = Math.max(0, Math.min(1, (proximity - 0.55) / 0.45));
    // Water is an accent beneath the music, not the foreground sound. Keep
    // cracks on their own path so they remain recognizable at this lower level.
    this.waterLevel.gain.setTargetAtTime(distanceGain * 0.1, this.context.currentTime, 0.25);
    const gain = audible ? (0.24 + distanceGain * 0.56) * (ducked ? 0.28 : 1) : 0;
    this.master.gain.setTargetAtTime(gain, this.context.currentTime, 0.18);
  }

  playCrack() {
    if (this.context.state !== "running") return;
    const source = this.context.createBufferSource();
    source.buffer = this.crack;
    source.connect(this.master);
    this.oneShots.add(source);
    source.onended = () => { source.disconnect(); this.oneShots.delete(source); };
    source.start();
  }

  dispose() {
    this.water.stop();
    this.water.disconnect();
    this.waterLevel.disconnect();
    this.oneShots.forEach(source => { source.stop(); source.disconnect(); });
    this.oneShots.clear();
    this.master.disconnect();
    void this.context.close().catch(() => {});
  }
}
