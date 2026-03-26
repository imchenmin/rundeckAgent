/**
 * Voice alert module – speaks alerts using Web Speech API.
 */

let enabled = false

export function setVoiceAlertEnabled(value) {
  enabled = value
}

export function isVoiceAlertEnabled() {
  return enabled
}

export function speakAlert(text) {
  if (!enabled) return
  if (!('speechSynthesis' in window)) {
    console.warn('Speech synthesis not supported')
    return
  }

  // Cancel any ongoing speech
  window.speechSynthesis.cancel()

  const utterance = new SpeechSynthesisUtterance(text)
  utterance.lang = 'zh-CN'
  utterance.rate = 1.1
  utterance.pitch = 1.0
  utterance.volume = 1.0

  // Try to use a Chinese voice
  const voices = window.speechSynthesis.getVoices()
  const zhVoice = voices.find(v => v.lang.startsWith('zh'))
  if (zhVoice) {
    utterance.voice = zhVoice
  }

  window.speechSynthesis.speak(utterance)
}

export function playAlertSound() {
  if (!enabled) return
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)()
    const osc = ctx.createOscillator()
    const gain = ctx.createGain()
    osc.connect(gain)
    gain.connect(ctx.destination)
    osc.frequency.value = 880
    osc.type = 'sine'
    gain.gain.value = 0.3
    osc.start()
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.5)
    osc.stop(ctx.currentTime + 0.5)
  } catch (e) {
    console.warn('Alert sound failed:', e)
  }
}
