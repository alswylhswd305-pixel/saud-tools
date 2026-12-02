'use strict';

const { getEntry } = require('./dictionary');

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, character => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  })[character]);
}

function action(label, text, lang, title) {
  return `<button type="button" class="action say" data-say="${escapeHtml(text)}" data-lang="${lang}" aria-label="${escapeHtml(title)}">${escapeHtml(label)}</button>`;
}

function dictionaryContent(words, unknown = '') {
  const cards = words.map(word => {
    const entry = getEntry(word);
    if (!entry) return '';
    const [translation, description, example] = entry;
    return `<section class="card"><div class="card-heading"><code class="term" dir="ltr">${escapeHtml(word)}</code><h2>${escapeHtml(translation)}</h2></div>
      <p>${escapeHtml(description)}</p>
      <pre dir="ltr"><code>${escapeHtml(example)}</code></pre>
      <div class="actions">${action('انطق الكلمة', word, 'en', `انطق ${word} بالإنجليزية`)}${action('اقرأ الشرح', `${translation}. ${description}`, 'ar', `اقرأ شرح ${word} بالعربية`)}
      <button type="button" class="action ask" data-word="${escapeHtml(word)}" aria-label="اشرح ${escapeHtml(word)} باستخدام الموديل المحلي">اشرحها بالموديل المحلي</button></div></section>`;
  }).join('');
  const missing = unknown ? `<section class="card"><h2><code dir="ltr">${escapeHtml(unknown)}</code></h2>
    <p>هذه الكلمة ليست في قاموس رشيد. قد تكون اسماً لمتغير أو دالة أو مكتبة. استخدم «الانتقال إلى التعريف» في VS Code لمعرفة مصدرها.</p></section>` : '';
  return cards + missing;
}

function pronunciationContent(text) {
  return `<section class="card"><h2>النطق</h2><p class="spoken-text" dir="ltr">${escapeHtml(text)}</p>
    <div class="actions">${action('انطق مجدداً', text, 'en', 'انطق النص المحدد بالإنجليزية')}</div></section>`;
}

function aiContent({ code = '', answer = '', error = '' }) {
  const snippet = code ? `<pre dir="ltr"><code>${escapeHtml(code)}</code></pre>` : '';
  const explanation = answer ? `<div class="ai-answer">${escapeHtml(answer)}</div><div class="actions">${action('اقرأ الشرح', answer.slice(0, 1500), 'ar', 'اقرأ الشرح بالعربية')}</div>` : '';
  const problem = error ? `<p>تحقق من فتح LM Studio، وتحميل موديل محادثة، وتشغيل الخادم المحلي من تبويب Developer.</p><p class="error" role="alert">${escapeHtml(error)}</p>` : '';
  return `<section class="card">${snippet}${explanation}${problem}</section>`;
}

function renderPage(webview, { styleUri, scriptUri, viewId, title, content, hint = '', speechRate = -2 }) {
  const rate = Math.max(0.5, Math.min(1.5, 1 + (Number(speechRate) || 0) / 20));
  const csp = `default-src 'none'; style-src ${webview.cspSource}; script-src ${webview.cspSource};`;
  return `<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
    <meta http-equiv="Content-Security-Policy" content="${escapeHtml(csp)}">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <link rel="stylesheet" href="${escapeHtml(styleUri)}"><title>${escapeHtml(title)}</title></head>
    <body data-view-id="${escapeHtml(viewId)}" data-speech-rate="${rate}">
      <header><span class="brand">رشيد</span><h1>${escapeHtml(title)}</h1></header>
      <main>${content}</main>${hint ? `<footer>${escapeHtml(hint)}</footer>` : ''}
      <script src="${escapeHtml(scriptUri)}"></script></body></html>`;
}

module.exports = { escapeHtml, dictionaryContent, pronunciationContent, aiContent, renderPage };
