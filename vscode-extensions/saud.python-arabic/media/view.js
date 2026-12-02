'use strict';

const vscode = acquireVsCodeApi();
const viewId = document.body.dataset.viewId;
const speechRate = Number(document.body.dataset.speechRate) || 0.9;

function spokenForm(text) {
  return text.replace(/^_+|_+$/g, '').replace(/_+/g, ' ')
    .replace(/([a-z])([A-Z])/g, '$1 $2')
    .replace(/([A-Za-z])(\d)/g, '$1 $2');
}

function voices() {
  return new Promise(resolve => {
    const available = speechSynthesis.getVoices();
    if (available.length) {
      resolve(available);
      return;
    }
    let settled = false;
    const done = () => {
      if (settled) return;
      settled = true;
      speechSynthesis.removeEventListener('voiceschanged', done);
      clearTimeout(timer);
      resolve(speechSynthesis.getVoices());
    };
    speechSynthesis.addEventListener('voiceschanged', done);
    const timer = setTimeout(done, 1200);
  });
}

async function speak(text, language) {
  if (typeof speechSynthesis === 'undefined' || typeof SpeechSynthesisUtterance === 'undefined') {
    vscode.postMessage({ type: 'voiceError', viewId, language });
    return;
  }
  try {
    const available = await voices();
    const voice = available.find(item => (item.lang || '').toLowerCase().startsWith(language));
    if (!voice && language === 'ar') {
      vscode.postMessage({ type: 'voiceError', viewId, language });
      return;
    }
    const utterance = new SpeechSynthesisUtterance(language === 'en' ? spokenForm(text) : text);
    if (voice) utterance.voice = voice;
    utterance.lang = language === 'ar' ? 'ar-SA' : 'en-US';
    utterance.rate = speechRate;
    speechSynthesis.cancel();
    speechSynthesis.speak(utterance);
  } catch {
    vscode.postMessage({ type: 'voiceError', viewId, language });
  }
}

document.addEventListener('click', event => {
  const button = event.target.closest('button');
  if (!button) return;
  if (button.classList.contains('say')) {
    speak(button.dataset.say || '', button.dataset.lang || 'en');
  } else if (button.classList.contains('ask')) {
    vscode.postMessage({ type: 'ask', viewId, word: button.dataset.word });
  }
});

window.addEventListener('message', event => {
  const message = event.data;
  if (message?.type === 'speak' && String(message.viewId) === viewId) {
    speak(String(message.text || ''), message.language === 'ar' ? 'ar' : 'en');
  }
});

vscode.postMessage({ type: 'ready', viewId });
