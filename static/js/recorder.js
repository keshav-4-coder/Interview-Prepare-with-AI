// Records the microphone and returns a small WAV file, which every browser can make and the AI can read.
const RATE = 16000

export class Recorder {
  async start(onLevel) {
    this.stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } })
    this.recorder = new MediaRecorder(this.stream)
    this.chunks = []
    this.recorder.ondataavailable = (event) => event.data.size && this.chunks.push(event.data)

    this.context = new AudioContext()
    const meter = this.context.createAnalyser()
    meter.fftSize = 1024
    this.context.createMediaStreamSource(this.stream).connect(meter)
    const samples = new Uint8Array(meter.fftSize)
    const watch = () => {
      if (!this.stream) return
      meter.getByteTimeDomainData(samples)
      let sum = 0
      for (const value of samples) sum += ((value - 128) / 128) ** 2
      onLevel(Math.sqrt(sum / samples.length))
      requestAnimationFrame(watch)
    }
    this.recorder.start()
    watch()
  }

  async stop() {
    await new Promise((done) => {
      this.recorder.onstop = done
      this.recorder.stop()
    })
    this.release()
    const sound = await new Blob(this.chunks).arrayBuffer()
    const decoder = new OfflineAudioContext(1, 1, RATE)
    const decoded = await decoder.decodeAudioData(sound)
    const offline = new OfflineAudioContext(1, Math.ceil(decoded.duration * RATE), RATE)
    const source = offline.createBufferSource()
    source.buffer = decoded
    source.connect(offline.destination)
    source.start()
    return wav((await offline.startRendering()).getChannelData(0))
  }

  release() {
    this.stream?.getTracks().forEach((track) => track.stop())
    this.stream = null
    this.context?.close()
    this.context = null
  }
}

function wav(samples) {
  const view = new DataView(new ArrayBuffer(44 + samples.length * 2))
  const text = (at, value) => [...value].forEach((c, i) => view.setUint8(at + i, c.charCodeAt(0)))
  text(0, 'RIFF')
  view.setUint32(4, 36 + samples.length * 2, true)
  text(8, 'WAVEfmt ')
  view.setUint32(16, 16, true)
  view.setUint16(20, 1, true)
  view.setUint16(22, 1, true)
  view.setUint32(24, RATE, true)
  view.setUint32(28, RATE * 2, true)
  view.setUint16(32, 2, true)
  view.setUint16(34, 16, true)
  text(36, 'data')
  view.setUint32(40, samples.length * 2, true)
  samples.forEach((s, i) => view.setInt16(44 + i * 2, Math.max(-1, Math.min(1, s)) * 0x7fff, true))
  return new Blob([view], { type: 'audio/wav' })
}
