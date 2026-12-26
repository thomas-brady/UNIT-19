// Scoring for one round. Distances are measured in half-frame-heights.
export const LOCK_RADIUS = 0.3;
const GRACE = 0.3;   // short detection dropouts do not break a lock

export class Round {
  constructor(seconds) {
    Object.assign(this, { seconds, elapsed: 0, score: 0, visible: 0, locked: 0,
      closeness: 0, streak: 0, best: 0, gap: 0, samples: [], nextSample: 0 });
  }

  get multiplier() { return Math.min(4, 1 + Math.floor(this.streak / 5)); }
  get timeLeft() { return Math.max(0, this.seconds - this.elapsed); }
  get done() { return this.elapsed >= this.seconds; }

  /** offset: distance from the aim point, or null when the ball is not seen. */
  update(dt, offset) {
    dt = Math.min(dt, this.seconds - this.elapsed);
    if (dt <= 0) return;
    this.elapsed += dt;
    const seen = offset !== null;
    const locked = seen && offset <= LOCK_RADIUS;
    if (seen) {
      const close = Math.max(0, 1 - offset);
      this.visible += dt;
      this.closeness += close * dt;
      this.score += 100 * close * dt;
    }
    if (locked) {
      this.gap = 0;
      this.streak += dt;
      this.locked += dt;
      this.score += 50 * this.multiplier * dt;
      this.best = Math.max(this.best, this.streak);
    } else {
      this.gap += dt;
      if (this.gap > GRACE) this.streak = 0;
    }
    if (this.elapsed >= this.nextSample) {
      this.samples.push({ t: this.elapsed, seen, offset, score: this.score });
      this.nextSample += 0.2;
    }
  }

  summary() {
    const t = this.elapsed || 1;
    const pct = v => Math.round(100 * v / t);
    const accuracy = pct(this.closeness);
    return { score: Math.round(this.score), accuracy, visible: pct(this.visible),
      locked: pct(this.locked), bestLock: Math.round(this.best * 10) / 10,
      grade: accuracy >= 80 ? 'S' : accuracy >= 65 ? 'A' : accuracy >= 50 ? 'B' : accuracy >= 35 ? 'C' : 'D' };
  }
}
