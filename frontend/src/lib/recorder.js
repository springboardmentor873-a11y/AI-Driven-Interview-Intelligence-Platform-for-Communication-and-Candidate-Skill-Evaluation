// Crash-proof answer recording.
// MediaRecorder emits a chunk every second. Each chunk is written to IndexedDB first, then uploaded in the
// background with an idempotent PUT. A chunk is removed from IndexedDB only after the server confirms it, so a
// tab crash, reload or network drop loses nothing: on the next load the pending chunks are uploaded and the new
// recording continues as a new segment of the same answer.
import { api } from '../api'

const DB = 'smarthire-recordings'
const VERSION = 1

function openDb() {
  return new Promise((resolve) => {
    if (typeof indexedDB === 'undefined') return resolve(null)
    let req
    try { req = indexedDB.open(DB, VERSION) } catch { return resolve(null) }
    req.onupgradeneeded = () => {
      const db = req.result
      if (!db.objectStoreNames.contains('chunks')) db.createObjectStore('chunks', { keyPath: 'id' }).createIndex('aid', 'aid')
      if (!db.objectStoreNames.contains('meta')) db.createObjectStore('meta', { keyPath: 'aid' })
    }
    req.onsuccess = () => resolve(req.result)
    req.onerror = () => resolve(null)
  })
}

const memory = { chunks: new Map(), meta: new Map() } // fallback when IndexedDB is unavailable

function tx(db, store, mode, fn) {
  return new Promise((resolve, reject) => {
    const t = db.transaction(store, mode)
    const s = t.objectStore(store)
    let out
    Promise.resolve(fn(s)).then((v) => { out = v })
    t.oncomplete = () => resolve(out)
    t.onerror = () => reject(t.error)
  })
}

const reqP = (r) => new Promise((res, rej) => { r.onsuccess = () => res(r.result); r.onerror = () => rej(r.error) })

export class ChunkStore {
  constructor() { this.dbp = openDb() }

  async durable() { return Boolean(await this.dbp) }

  async putChunk(c) {
    const db = await this.dbp
    if (!db) { memory.chunks.set(c.id, c); return }
    await tx(db, 'chunks', 'readwrite', (s) => s.put(c))
  }

  async deleteChunk(id) {
    const db = await this.dbp
    if (!db) { memory.chunks.delete(id); return }
    await tx(db, 'chunks', 'readwrite', (s) => s.delete(id))
  }

  async chunksFor(aid) {
    const db = await this.dbp
    if (!db) return [...memory.chunks.values()].filter((c) => c.aid === aid)
    return tx(db, 'chunks', 'readonly', (s) => reqP(s.index('aid').getAll(aid)))
  }

  async getMeta(aid) {
    const db = await this.dbp
    if (!db) return memory.meta.get(aid) || null
    return (await tx(db, 'meta', 'readonly', (s) => reqP(s.get(aid)))) || null
  }

  async setMeta(m) {
    const db = await this.dbp
    if (!db) { memory.meta.set(m.aid, m); return }
    await tx(db, 'meta', 'readwrite', (s) => s.put(m))
  }

  async clear(aid) {
    for (const c of await this.chunksFor(aid)) await this.deleteChunk(c.id)
    const db = await this.dbp
    if (!db) { memory.meta.delete(aid); return }
    await tx(db, 'meta', 'readwrite', (s) => s.delete(aid))
  }
}

export const store = new ChunkStore()

// FEATURE_RESUMABLE_UPLOAD=false keeps chunks in memory only: uploads still retry, but a crash or reload loses
// whatever had not reached the server yet.
export function setDurableStorage(enabled) {
  store.dbp = enabled ? openDb() : Promise.resolve(null)
}

export function pickMime(kind = 'audio') {
  const list = kind === 'audio' ? ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4'] : ['video/webm;codecs=vp9,opus', 'video/webm', 'video/mp4']
  return list.find((m) => window.MediaRecorder?.isTypeSupported?.(m)) || ''
}

export class Uploader {
  constructor({ sid, aid, onChange }) {
    this.sid = sid; this.aid = aid; this.onChange = onChange
    this.running = false; this.failures = 0
  }

  async pending() { return (await store.chunksFor(this.aid)).length }

  async drain() {
    if (this.running) return
    this.running = true
    try {
      for (;;) {
        const chunks = (await store.chunksFor(this.aid)).sort((a, b) => a.seg - b.seg || a.idx - b.idx)
        this.onChange?.({ pending: chunks.length, failures: this.failures })
        if (!chunks.length) break
        if (typeof navigator !== 'undefined' && navigator.onLine === false) { await sleep(1500); continue }
        const c = chunks[0]
        try {
          await api.put(`/api/interviews/${this.sid}/answers/${this.aid}/segments/${c.seg}/chunks/${c.idx}`, c.blob,
            { headers: { 'Content-Type': 'application/octet-stream' } })
          await store.deleteChunk(c.id)
          this.failures = 0
        } catch (e) {
          if (e.response?.status === 409) { await store.clear(this.aid); break } // answer already submitted
          this.failures += 1
          await sleep(Math.min(8000, 500 * 2 ** this.failures))
        }
      }
    } finally {
      this.running = false
    }
  }

  async waitUntilEmpty(timeoutMs = 30000) {
    const t0 = Date.now()
    this.drain()
    while (Date.now() - t0 < timeoutMs) {
      if (!(await this.pending())) return true
      await sleep(300)
      this.drain()
    }
    return false
  }
}

export class AnswerRecorder {
  constructor({ sid, aid, stream, onChange }) {
    this.sid = sid; this.aid = aid; this.stream = stream
    this.uploader = new Uploader({ sid, aid, onChange })
    this.idx = 0; this.seg = 0; this.rec = null
  }

  async start() {
    const meta = (await store.getMeta(this.aid)) || { aid: this.aid, sid: this.sid, counts: {} }
    this.meta = meta
    this.seg = Object.keys(meta.counts).length ? Math.max(...Object.keys(meta.counts).map(Number)) + 1 : 0
    this.idx = 0
    const tracks = this.stream?.getAudioTracks() || []
    if (!tracks.length || !window.MediaRecorder) return false
    this.rec = new MediaRecorder(new MediaStream(tracks), { mimeType: pickMime('audio') || undefined, audioBitsPerSecond: 48000 })
    this.rec.ondataavailable = async (e) => {
      if (!e.data?.size) return
      const idx = this.idx++
      this.meta.counts[this.seg] = idx + 1
      await store.putChunk({ id: `${this.aid}:${this.seg}:${idx}`, aid: this.aid, seg: this.seg, idx, blob: e.data })
      await store.setMeta(this.meta)
      this.uploader.drain()
    }
    this.rec.start(1000)
    return true
  }

  stop() {
    return new Promise((resolve) => {
      if (!this.rec || this.rec.state === 'inactive') return resolve(this.manifest())
      this.rec.onstop = () => setTimeout(() => resolve(this.manifest()), 50)
      this.rec.stop()
    })
  }

  manifest() { return { ...(this.meta?.counts || {}) } }
}

export async function resumeUploads(sid, aid, onChange) {
  const meta = await store.getMeta(aid)
  const up = new Uploader({ sid, aid, onChange })
  up.drain()
  return { manifest: { ...(meta?.counts || {}) }, uploader: up }
}

export async function submitAnswer(sid, aid, body, uploader) {
  await uploader?.waitUntilEmpty(30000)
  for (let attempt = 0; attempt < 4; attempt++) {
    try {
      const { data } = await api.post(`/api/interviews/${sid}/answers/${aid}/submit`, body)
      await store.clear(aid)
      return data
    } catch (e) {
      if (e.response?.status !== 409 || !e.response.data?.missing) throw e
      await uploader?.waitUntilEmpty(15000) // re-send whatever is still in IndexedDB
      const left = await store.chunksFor(aid)
      if (!left.length && attempt >= 2) {
        // The missing chunks are gone from this device (e.g. a different browser). Submit what arrived.
        const have = { ...body.manifest }
        for (const [seg, idx] of e.response.data.missing) have[seg] = Math.min(have[seg] ?? idx, idx)
        body = { ...body, manifest: have }
      }
    }
  }
  throw new Error('Some audio could not be uploaded. Check your connection and try again.')
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
