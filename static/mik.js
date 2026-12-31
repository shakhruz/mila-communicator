/* Микрофон → 16 кГц, 16 бит, куски по 64 мс. Живёт в звуковом потоке браузера: страница занята — звук не рвётся. */
class Mik extends AudioWorkletProcessor {
  constructor() { super(); this.shag = sampleRate / 16000; this.poz = 0; this.sum = 0; this.n = 0; this.b = new Int16Array(1024); this.k = 0; }
  process(vh) {
    const x = vh[0][0]; if (!x) return true;
    for (let i = 0; i < x.length; i++) {
      this.sum += x[i]; this.n++; this.poz++;
      if (this.poz >= this.shag) {
        this.poz -= this.shag; const v = Math.max(-1, Math.min(1, this.sum / this.n)); this.sum = 0; this.n = 0;
        this.b[this.k++] = v < 0 ? v * 32768 : v * 32767;
        if (this.k === 1024) { const c = this.b; this.port.postMessage(c.buffer, [c.buffer]); this.b = new Int16Array(1024); this.k = 0; }
      }
    }
    return true;
  }
}
registerProcessor("mik", Mik);
