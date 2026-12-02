// Monta docs/demo/finsight-demo.mp4: cartões de título + gravação real + legendas (FFmpeg).
// Requer: docs/demo/build/walkthrough.webm e scenes.json (de record-demo.mjs) e ffmpeg no PATH.
import { execFileSync } from 'node:child_process'
import { readFileSync, writeFileSync } from 'node:fs'
import path from 'node:path'
import { chromium } from 'playwright-core'

const DEMO = path.resolve(import.meta.dirname, '../../docs/demo')
const BUILD = path.join(DEMO, 'build')
const { trimStart, scenes } = JSON.parse(readFileSync(path.join(BUILD, 'scenes.json'), 'utf8'))
const ff = (...args) => execFileSync('ffmpeg', ['-y', '-loglevel', 'error', ...args], { cwd: BUILD, stdio: 'inherit' })

// Narração (mesmas falas de docs/demo/video-script.md), usada como legenda.
const LINES = {
  title: 'FinSight AI is a research platform for financial documents. Every answer it gives points to the page it came from.',
  problem:
    'Analysts spend hours searching annual and quarterly reports. A generic chatbot answers fast, but invents numbers and never says where they came from. In finance, an answer without a source is useless.',
  overview:
    'This workspace holds reports from three fictional companies. Each one was parsed, split into chunks, embedded with a local model and indexed in PostgreSQL with pgvector.',
  upload:
    'Uploading returns immediately. A Celery worker extracts the text, keeps page numbers, detects headings and tables, infers company and period, and indexes the document.',
  research:
    'A question: why did Northwind revenue fall in 2024? Vector and full-text search run together, are fused with reciprocal rank fusion, and a local cross-encoder reranks the candidates.',
  evidence:
    'Each claim carries a source marker. The backend checks that every marker exists and every number appears in the cited source. These answers come from the mock provider, and the interface says so.',
  pdf: 'One click opens the original PDF on the cited page, with the excerpt highlighted.',
  trace: 'The retrieval trace shows vector rank, text rank, fused score and rerank score for each candidate.',
  unanswerable: 'When the documents do not cover a question, like revenue in 2019, FinSight says so instead of guessing.',
  compare:
    'Comparisons use figures extracted from tables and computed in Python with decimals. Every value links to its page; no language model is involved.',
  evaluation:
    'Quality is measured: recall, MRR and nDCG for six retrieval setups, plus faithfulness, citation correctness and abstention on unanswerable questions.',
  architecture:
    'Under the hood: FastAPI, Celery, PostgreSQL with pgvector, local embedding and reranking models, and a provider layer for Anthropic, OpenAI or a local model.',
  close: 'FinSight AI. Answers you can check.',
}

// Cartões renderizados com as cores e a fonte do produto.
const CARDS = {
  title: { secs: 12, html: `<h1>FinSight AI</h1><p>Answers from your own financial reports,<br/>each linked to the page it came from.</p>` },
  problem: {
    secs: 20,
    html: `<ul><li>Hours spent searching long PDF reports</li><li>Chatbots answer fast and invent numbers</li><li>In finance, no source means no answer</li></ul>`,
  },
  architecture: {
    secs: 22,
    html: `<div class="arch"><div>React · TypeScript</div><b>→</b><div>FastAPI · SSE</div><b>→</b><div class="d">RAG engine<small>hybrid search · RRF · cross-encoder<br/>context · grounded generation<br/>citation &amp; figure validation</small></div><b>→</b><div>PostgreSQL<small>pgvector · full-text</small></div></div><p class="s">Celery worker: extraction · OCR · chunking · embeddings · metrics</p>`,
  },
  close: { secs: 8, html: `<h1>FinSight AI</h1><p>Answers you can check.</p>` },
}
const CSS = `body{margin:0;width:1440px;height:900px;display:flex;flex-direction:column;justify-content:center;padding:0 140px;box-sizing:border-box;background:#f2f4f7;color:#0a0a0a;font-family:Geist,Inter,system-ui,sans-serif}
h1{font-size:88px;letter-spacing:-.03em;margin:0 0 24px}p{font-size:34px;line-height:1.35;margin:0;color:#3d3d3d}
ul{font-size:46px;line-height:1.5;margin:0;padding-left:40px}li::marker{color:#1d5fbf}
.arch{display:flex;align-items:center;gap:22px;font-size:26px}.arch div{background:#fff;border:1px solid #e3e6ea;border-radius:8px;padding:22px 26px}.arch .d{border-color:#1d5fbf}
.arch small{display:block;font-size:18px;color:#5f6368;margin-top:8px;line-height:1.4}.arch b{color:#8a8a8a;font-weight:400}.s{font-size:24px;margin-top:40px}`

const browser = await chromium.launch({ channel: 'chrome', headless: true })
const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, locale: 'en-US' })
for (const [id, card] of Object.entries(CARDS)) {
  await page.setContent(`<style>${CSS}</style>${card.html}`)
  await page.screenshot({ path: path.join(BUILD, `${id}.png`) })
}
await browser.close()

const clip = (id, secs) =>
  ff('-loop', '1', '-t', String(secs), '-i', `${id}.png`, '-r', '30', '-vf', 'setsar=1,format=yuv420p', '-c:v', 'libx264', '-crf', '20', `${id}.mp4`)
for (const [id, card] of Object.entries(CARDS)) clip(id, card.secs)

const end = scenes.find((s) => s.id === 'end').start
const walkSecs = end - trimStart
ff('-ss', trimStart.toFixed(2), '-t', walkSecs.toFixed(2), '-i', 'walkthrough.webm', '-r', '30', '-vf', 'setsar=1,format=yuv420p', '-c:v', 'libx264', '-crf', '20', 'walk.mp4')

const order = ['title', 'problem', 'walk', 'architecture', 'close']
writeFileSync(path.join(BUILD, 'concat.txt'), order.map((id) => `file '${id}.mp4'`).join('\n'))
ff('-f', 'concat', '-safe', '0', '-i', 'concat.txt', '-c', 'copy', 'joined.mp4')

// Legendas: cada fala ocupa o tempo da sua cena, quebrada em blocos curtos.
const spans = []
let t = 0
spans.push(['title', t, (t += CARDS.title.secs)])
spans.push(['problem', t, (t += CARDS.problem.secs)])
const walkScenes = scenes.filter((s) => s.id !== 'end')
walkScenes.forEach((s, i) => {
  const next = i + 1 < walkScenes.length ? walkScenes[i + 1].start : end
  spans.push([s.id, t + (s.start - trimStart), t + (next - trimStart)])
})
t += walkSecs
spans.push(['architecture', t, (t += CARDS.architecture.secs)])
spans.push(['close', t, (t += CARDS.close.secs)])

const ts = (x) => {
  const ms = Math.round(x * 1000)
  const h = String(Math.floor(ms / 3600000)).padStart(2, '0')
  const m = String(Math.floor((ms % 3600000) / 60000)).padStart(2, '0')
  const s = String(Math.floor((ms % 60000) / 1000)).padStart(2, '0')
  return `${h}:${m}:${s},${String(ms % 1000).padStart(3, '0')}`
}
const chunks = (text) => {
  const out = []
  let cur = ''
  for (const w of text.split(' ')) {
    if ((cur + ' ' + w).trim().length > 84) {
      out.push(cur.trim())
      cur = w
    } else cur += ' ' + w
  }
  if (cur.trim()) out.push(cur.trim())
  return out
}
let n = 0
const srt = []
for (const [id, a, b] of spans) {
  const parts = chunks(LINES[id])
  const step = (b - a) / parts.length
  parts.forEach((p, i) => srt.push(`${++n}\n${ts(a + i * step + 0.2)} --> ${ts(a + (i + 1) * step - 0.1)}\n${p}\n`))
}
writeFileSync(path.join(BUILD, 'captions.srt'), srt.join('\n'))
writeFileSync(path.join(DEMO, 'finsight-demo.srt'), srt.join('\n'))

const style = 'FontName=Arial,FontSize=11,PrimaryColour=&H00FFFFFF,BackColour=&H99000000,BorderStyle=4,Outline=0,Shadow=0,MarginV=28'
ff('-i', 'joined.mp4', '-vf', `subtitles=captions.srt:original_size=1440x900:force_style='${style}'`, '-c:v', 'libx264', '-crf', '22', '-preset', 'medium', '-movflags', '+faststart', path.join(DEMO, 'finsight-demo.mp4'))
console.log(`video: ${(t / 60).toFixed(1)} min -> docs/demo/finsight-demo.mp4`)
