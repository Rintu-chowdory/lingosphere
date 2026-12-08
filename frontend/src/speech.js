// Browser speech helpers: text-to-speech (listening + shadowing) and speech recognition.

let cachedVoices = [];

export function loadVoices() {
  return new Promise((resolve) => {
    if (typeof window === "undefined" || !window.speechSynthesis) return resolve([]);
    const existing = window.speechSynthesis.getVoices();
    if (existing && existing.length) {
      cachedVoices = existing;
      return resolve(existing);
    }
    const handler = () => {
      cachedVoices = window.speechSynthesis.getVoices();
      resolve(cachedVoices);
    };
    window.speechSynthesis.onvoiceschanged = handler;
    // Fallback in case the event never fires.
    setTimeout(handler, 600);
  });
}

function pickVoice(locale) {
  if (!cachedVoices.length) return null;
  const lang = (locale || "en-US").toLowerCase();
  const base = lang.split("-")[0];
  return (
    cachedVoices.find((v) => v.lang && v.lang.toLowerCase() === lang) ||
    cachedVoices.find((v) => v.lang && v.lang.toLowerCase().startsWith(base)) ||
    null
  );
}

export function speak(text, locale = "en-US", rate = 1) {
  if (typeof window === "undefined" || !window.speechSynthesis || !text) return;
  window.speechSynthesis.cancel();
  const utter = new SpeechSynthesisUtterance(text);
  utter.lang = locale;
  utter.rate = rate;
  const voice = pickVoice(locale);
  if (voice) utter.voice = voice;
  window.speechSynthesis.speak(utter);
}

export function stopSpeaking() {
  if (typeof window !== "undefined" && window.speechSynthesis) window.speechSynthesis.cancel();
}

export function speechSupported() {
  return typeof window !== "undefined" && !!window.speechSynthesis;
}

// ---- Speech recognition (optional, browser-dependent) ----
export function recognitionSupported() {
  if (typeof window === "undefined") return false;
  return !!(window.SpeechRecognition || window.webkitSpeechRecognition);
}

export function createRecognizer(locale) {
  const Ctor = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Ctor) return null;
  const rec = new Ctor();
  rec.lang = locale || "en-US";
  rec.interimResults = false;
  rec.maxAlternatives = 1;
  return rec;
}

// Simple normalisation + similarity for scoring shadowing attempts.
function normalise(s) {
  return (s || "")
    .toLowerCase()
    .replace(/[\s\u3000、。！？!?.,，「」『』]/g, "")
    .trim();
}

export function similarity(a, b) {
  const x = normalise(a);
  const y = normalise(b);
  if (!x || !y) return 0;
  if (x === y) return 1;
  const dist = levenshtein(x, y);
  return Math.max(0, 1 - dist / Math.max(x.length, y.length));
}

function levenshtein(a, b) {
  const m = a.length;
  const n = b.length;
  const dp = Array.from({ length: m + 1 }, () => new Array(n + 1).fill(0));
  for (let i = 0; i <= m; i++) dp[i][0] = i;
  for (let j = 0; j <= n; j++) dp[0][j] = j;
  for (let i = 1; i <= m; i++) {
    for (let j = 1; j <= n; j++) {
      dp[i][j] = Math.min(
        dp[i - 1][j] + 1,
        dp[i][j - 1] + 1,
        dp[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1)
      );
    }
  }
  return dp[m][n];
}
