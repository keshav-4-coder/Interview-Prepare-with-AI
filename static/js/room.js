import { Recorder } from './recorder.js'

const { questions, typing: typingOnly } = JSON.parse(document.getElementById('data').textContent)
const $ = (id) => document.getElementById(id)
const token = document.querySelector('[name=csrfmiddlewaretoken]').value
const LIMIT = 240 // seconds

let index = questions.findIndex((q) => !q.done)
let typing = typingOnly || !navigator.mediaDevices || !window.MediaRecorder
let recorder = null
let sound = null
let seconds = 0
let timer = 0
let leaving = false
const sending = new Map() // answers still on their way, by question number
const failed = new Map()

const say = (text) => ($('message').textContent = text)
const clock = () => ($('clock').textContent = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`)

function show() {
  if (index < 0 || index >= questions.length) return finish()
  $('place').textContent = `Question ${index + 1} of ${questions.length}`
  $('question').textContent = questions[index].question
  $('text').value = ''
  sound = null
  seconds = 0
  clock()
  draw()
}

function draw() {
  $('typing').hidden = !typing
  $('recorder').hidden = typing || (!recorder && !sound)
  $('redo').hidden = typing || !sound
  $('mode').hidden = typingOnly || Boolean(recorder)
  $('skip').hidden = Boolean(recorder)
  $('mode').textContent = typing ? 'Speak instead' : 'Type instead'
  $('main').textContent = typing || sound ? 'Send answer' : recorder ? 'Stop' : 'Start answering'
  $('room').classList.toggle('live', Boolean(recorder))
}

const canvas = $('wave')
const pen = canvas.getContext('2d')
let levels = []
function wave(level) {
  levels = [...levels.slice(-79), level]
  pen.clearRect(0, 0, canvas.width, canvas.height)
  pen.fillStyle = '#ffd83d'
  levels.forEach((value, i) => {
    const height = Math.max(3, Math.min(1, value * 5) * canvas.height)
    pen.fillRect(i * 8, (canvas.height - height) / 2, 5, height)
  })
}

async function record() {
  speechSynthesis?.cancel()
  sound = null
  seconds = 0
  levels = []
  const next = new Recorder()
  try {
    await next.start(wave)
  } catch {
    next.release()
    typing = true
    draw()
    return say('I can’t use the microphone. Allow it in your browser, or type your answer.')
  }
  recorder = next
  say('')
  clock()
  draw()
  timer = setInterval(() => {
    seconds += 1
    clock()
    if (seconds >= LIMIT) stop()
  }, 1000)
}

async function stop() {
  if (!recorder) return
  clearInterval(timer)
  const finished = recorder
  recorder = null
  $('main').disabled = true
  try {
    sound = await finished.stop()
    say(seconds < 5 ? 'That was very short. Send it, or record again.' : '')
  } catch {
    say('That recording didn’t work. Try again, or type your answer.')
  }
  $('main').disabled = false
  draw()
}

async function post(number, build) {
  const body = new FormData()
  build(body)
  const reply = await fetch(questions[number].url, { method: 'POST', body, headers: { 'X-CSRFToken': token } })
  const data = await reply.json().catch(() => ({}))
  // A typed answer that is saved but not marked can be marked later, from the report.
  if (!reply.ok && !data.saved) throw new Error(data.error || 'That answer didn’t send.')
}

// Marking takes a few seconds, so it happens while the next question is already on screen.
function send(number, build) {
  failed.delete(number)
  const job = post(number, build)
    .catch((error) => failed.set(number, { build, reason: error.message || 'You seem to be offline.' }))
    .finally(() => {
      sending.delete(number)
      listFailed()
    })
  sending.set(number, job)
}

function listFailed() {
  $('retry').replaceChildren(
    ...[...failed].map(([number, { build, reason }]) => {
      const item = document.createElement('li')
      item.append(`Question ${number + 1}: ${reason} `)
      const again = document.createElement('button')
      again.type = 'button'
      again.className = 'plain'
      again.textContent = 'Send again'
      again.onclick = () => {
        send(number, build)
        listFailed()
        if (index >= questions.length) finish()
      }
      item.append(again)
      return item
    }),
  )
}

function next(build) {
  send(index, build)
  index += 1
  while (index < questions.length && questions[index].done) index += 1
  say('')
  show()
}

async function finish() {
  index = questions.length
  speechSynthesis?.cancel()
  $('place').textContent = 'All done'
  $('question').textContent = sending.size ? 'Reading your answers' : 'Opening your notes'
  for (const id of ['recorder', 'typing', 'main', 'redo', 'mode', 'skip', 'speak']) $(id).hidden = true
  await Promise.all(sending.values())
  if (failed.size) {
    $('question').textContent = 'One more thing'
    say('Some answers didn’t get through. Send them again, or carry on without them.')
    $('main').hidden = false
    $('main').textContent = 'Carry on without them'
    $('main').onclick = leave
    return
  }
  leave()
}
function leave() {
  leaving = true
  $('finish').submit()
}

$('main').onclick = () => {
  if (typing) {
    const text = $('text').value.trim()
    if (!text) return say('Type an answer first, or skip this one.')
    return next((body) => body.append('text', text))
  }
  if (recorder) return stop()
  if (sound) {
    const file = sound
    return next((body) => body.append('audio', file, 'answer.wav'))
  }
  record()
}
$('redo').onclick = record
$('mode').onclick = () => {
  typing = !typing
  say('')
  draw()
  if (typing) $('text').focus()
}
$('skip').onclick = () => next((body) => body.append('skip', '1'))
$('speak').onclick = () => {
  speechSynthesis.cancel()
  speechSynthesis.speak(new SpeechSynthesisUtterance(questions[index].question))
}
$('speak').hidden = !('speechSynthesis' in window)
$('typing').onsubmit = (event) => event.preventDefault()
window.addEventListener('beforeunload', (event) => {
  if (!leaving && (recorder || sound || sending.size)) event.preventDefault()
})
show()
