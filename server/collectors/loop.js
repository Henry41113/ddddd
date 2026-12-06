/**
 * Boucle d'interrogation avec intervalle dynamique, déclenchement immédiat
 * et attente progressive en cas d'erreur (pour ménager le PSN).
 */
export class PollLoop {
  constructor({ name, run, interval, onError, onSchedule }) {
    this.name = name;
    this.run = run; // async () => void
    this.interval = interval; // () => ms
    this.onError = onError; // (err) => number | void (ms d'attente imposé)
    this.onSchedule = onSchedule; // (date) => void
    this.timer = null;
    this.running = false;
    this.stopped = true;
    this.failures = 0;
  }

  start(delay = 0) {
    this.stopped = false;
    this.#schedule(delay);
  }

  stop() {
    this.stopped = true;
    clearTimeout(this.timer);
  }

  /** Relance dès que possible (ex : une session vient de commencer). */
  trigger(delay = 0) {
    if (this.stopped) return;
    if (this.running) {
      this.rerun = true;
      return;
    }
    this.#schedule(delay);
  }

  #schedule(delay) {
    clearTimeout(this.timer);
    const at = new Date(Date.now() + delay);
    this.onSchedule?.(at);
    this.timer = setTimeout(() => this.#tick(), delay);
  }

  async #tick() {
    if (this.stopped) return;
    this.running = true;
    let wait;
    try {
      await this.run();
      this.failures = 0;
      wait = this.interval();
    } catch (err) {
      this.failures += 1;
      const imposed = this.onError?.(err);
      const backoff = Math.min(15 * 60_000, this.interval() * 2 ** Math.min(this.failures, 5));
      wait = Math.max(imposed || 0, backoff);
    } finally {
      this.running = false;
    }
    if (this.rerun) {
      this.rerun = false;
      wait = Math.min(wait, 1000);
    }
    if (!this.stopped) this.#schedule(wait);
  }
}
