'use strict';
// مختبر تحسين الضاد: يسجل الأخطاء محلياً، ويطلب من LM Studio قواعد لغوية صغيرة فقط.
// لا يسمح للذكاء بتعديل كود الإضافة أو تشغيل كود مولّد.
const fs = require('fs');
const path = require('path');
const http = require('http');
const https = require('https');
const net = require('net');
const { URL } = require('url');

function ensureDir(p) { fs.mkdirSync(p, { recursive: true }); }
function readJson(p, fallback) { try { return JSON.parse(fs.readFileSync(p, 'utf8')); } catch { return fallback; } }
function writeJson(p, obj) { ensureDir(path.dirname(p)); fs.writeFileSync(p, JSON.stringify(obj, null, 2), 'utf8'); }

function paths(context) {
  const root = context.globalStorageUri.fsPath;
  ensureDir(root);
  return {
    root,
    reports: path.join(root, 'error-memory.json'),
    rules: path.join(root, 'learned-rules.json'),
    backups: path.join(root, 'rule-backups')
  };
}

function parseLineNumber(err) {
  const s = String(err || '');
  const m = s.match(/السطر\s+(\d+)/) || s.match(/line\s+(\d+)/i);
  return m ? Math.max(1, Number(m[1])) : null;
}

function recordFailure(context, file, err, version) {
  const p = paths(context);
  const list = readJson(p.reports, []);
  let sourceLine = '';
  let program = '';
  const line = parseLineNumber(err);
  try {
    program = fs.readFileSync(file, 'utf8');
    const src = program.split(/\r?\n/);
    if (line && src[line - 1] !== undefined) sourceLine = src[line - 1].trim();
    if (!sourceLine) sourceLine = src.find(x => x.trim())?.trim() || '';
  } catch {}
  const report = {
    id: Date.now().toString(36),
    at: new Date().toISOString(),
    version: version || '',
    file: path.basename(file || ''),
    line,
    source: sourceLine.slice(0, 500),
    program: program.slice(0, 12000),
    error: String(err || '').slice(0, 2500),
    status: 'new'
  };
  list.push(report);
  while (list.length > 100) list.shift();
  writeJson(p.reports, list);
  return report;
}

function getStats(context) {
  const p = paths(context);
  const reports = readJson(p.reports, []);
  const rules = readJson(p.rules, { aliases: {}, ignore: [] });
  return {
    reports: reports.length,
    unresolved: reports.filter(x => x.status !== 'learned').length,
    aliases: Object.keys(rules.aliases || {}).length,
    ignore: (rules.ignore || []).length,
    latest: reports[reports.length - 1] || null,
    rulesPath: p.rules
  };
}

function recordSuggestion(context, report, suggestion) {
  const p = paths(context);
  const reports = readJson(p.reports, []);
  const hit = reports.find(x => x.id === report.id);
  if (hit) { hit.status = 'suggested'; hit.suggestion = suggestion; writeJson(p.reports, reports); }
}

function localUrl(base, endpoint) {
  let url;
  try { url = new URL(String(base || '').replace(/\/$/, '') + endpoint); }
  catch { throw new Error('عنوان LM Studio غير صحيح'); }
  const host = url.hostname.toLowerCase().replace(/^\[|\]$/g, '');
  const loopback = host === 'localhost' || host === '::1' || (net.isIP(host) === 4 && host.startsWith('127.'));
  if (!['http:', 'https:'].includes(url.protocol) || !loopback || url.username || url.password) {
    throw new Error('مختبر الضاد يتصل بـ LM Studio المحلي فقط');
  }
  return url;
}

function localRequest(base, endpoint, body, timeoutMs = 25000) {
  return new Promise((resolve, reject) => {
    let u;
    try { u = localUrl(base, endpoint); } catch (error) { return reject(error); }
    const mod = u.protocol === 'https:' ? https : http;
    const data = Buffer.from(JSON.stringify(body || {}), 'utf8');
    const req = mod.request(u, { method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Content-Length': data.length } }, res => {
      const chunks = [];
      res.on('data', c => chunks.push(c));
      res.on('end', () => {
        const text = Buffer.concat(chunks).toString('utf8');
        if (res.statusCode < 200 || res.statusCode >= 300) return reject(new Error('LM Studio: ' + res.statusCode));
        try { resolve(JSON.parse(text)); } catch { reject(new Error('رد LM Studio مو JSON')); }
      });
    });
    req.setTimeout(timeoutMs, () => req.destroy(new Error('انتهى وقت LM Studio')));
    req.on('error', reject); req.end(data);
  });
}

async function getModel(base, preferred) {
  const u = localUrl(base, '/models');
  const text = await new Promise((resolve, reject) => {
    const mod = u.protocol === 'https:' ? https : http;
    const req = mod.get(u, res => { const c=[]; res.on('data',d=>c.push(d)); res.on('end',()=>resolve(Buffer.concat(c).toString('utf8'))); });
    req.setTimeout(5000, ()=>req.destroy(new Error('timeout'))); req.on('error', reject);
  });
  const data = JSON.parse(text).data || [];
  const ids = data.map(x => x.id).filter(x => x && !String(x).toLowerCase().includes('embed'));
  if (!ids.length) throw new Error('ما في موديل محمّل');
  return ids.includes(preferred) ? preferred : ids[0];
}

const ALLOWED_TARGETS = new Set([
  'زائد','ناقص','ضرب','قسمه','قسمة','كم','عدد','سعر','مجموع','اجمالي','إجمالي','الناتج','ناتج',
  'قل','قول','احسب','اسأل','ارسم','احفظ','افتح','ثم','في','على','من','خصم','باقي','زاد','صرفت'
]);

function cleanWord(s) { return String(s || '').trim(); }
function validateSuggestion(raw, report) {
  const out = { aliases: {}, ignore: [], reason: '' };
  if (!raw || typeof raw !== 'object') return out;
  const src = String(report.source || '');
  if (raw.aliases && typeof raw.aliases === 'object') {
    for (const [from0, to0] of Object.entries(raw.aliases)) {
      const from = cleanWord(from0), to = cleanWord(to0);
      if (!from || !to || from.length > 24 || to.length > 24) continue;
      if (!src.includes(from)) continue; // ما يتعلم كلمة ما كانت في الخطأ
      if (!ALLOWED_TARGETS.has(to)) continue;
      if (!/^[\u0600-\u06FF\s_]+$/u.test(from + to)) continue;
      out.aliases[from] = to;
    }
  }
  if (Array.isArray(raw.ignore)) {
    for (const x0 of raw.ignore) {
      const x = cleanWord(x0);
      if (!x || x.length > 20 || !src.includes(x)) continue;
      if (!/^[\u0600-\u06FF_]+$/u.test(x)) continue;
      if (['احسب','قل','قول','اسأل','ارسم','ثم','إذا','كرر'].includes(x)) continue;
      out.ignore.push(x);
    }
  }
  out.ignore = [...new Set(out.ignore)].slice(0, 4);
  out.reason = cleanWord(raw.reason).slice(0, 300);
  return out;
}

function extractJson(text) {
  text = String(text || '').replace(/<think>[\s\S]*?(?:<\/think>|$)/g, '').trim();
  const m = text.match(/\{[\s\S]*\}/);
  if (!m) throw new Error('الموديل ما رجع قاعدة JSON');
  return JSON.parse(m[0]);
}

async function suggestRule(report, config) {
  if (config?.mode !== 'experimental') throw new Error('تحليل الذكاء متاح في الوضع التجريبي فقط.');
  if (!report?.source) throw new Error('ما في سطر خطأ واضح');
  const base = String(config.base || 'http://127.0.0.1:1234/v1');
  const model = await getModel(base, String(config.model || ''));
  const system = `أنت مهندس لغة الضاد. المطلوب إصلاح لغوي صغير وآمن فقط، بدون كود وبدون regex.\n` +
    `ارجع JSON فقط بالشكل: {"aliases":{"كلمة المستخدم":"كلمة الضاد القياسية"},"ignore":["كلمة حشو"],"reason":"سبب قصير"}.\n` +
    `لا تقترح أكثر من قاعدتين. aliases هدفها فقط أحد الكلمات القياسية المعروفة. إذا لا يوجد إصلاح آمن ارجع aliases فارغ وignore فارغ.`;
  const user = `سطر المستخدم: ${report.source}\nالخطأ: ${report.error}`;
  const r = await localRequest(base, '/chat/completions', { model, temperature: 0, max_tokens: 350, stream: false,
    messages: [{ role: 'system', content: system }, { role: 'user', content: user }] }, 30000);
  return validateSuggestion(extractJson(r?.choices?.[0]?.message?.content || ''), report);
}

function mergeRules(current, suggestion) {
  const next = { version: 1, aliases: Object.assign({}, current.aliases || {}), ignore: [...(current.ignore || [])] };
  Object.assign(next.aliases, suggestion.aliases || {});
  next.ignore = [...new Set([...next.ignore, ...(suggestion.ignore || [])])];
  // سقف يمنع نمو القواعد بلا حدود
  const aliasEntries = Object.entries(next.aliases).slice(-40);
  next.aliases = Object.fromEntries(aliasEntries);
  next.ignore = next.ignore.slice(-40);
  return next;
}

async function applySuggestion(context, report, suggestion, runSelfTest, options = {}) {
  // أداة المختبر اليدوية فقط؛ لا يمكن استدعاؤها في المستقر أو من تحليل تلقائي.
  if (options.mode !== 'experimental') return { applied: false, reason: 'تعديل القواعد متاح في المختبر التجريبي فقط.' };
  const p = paths(context);
  if (!Object.keys(suggestion.aliases || {}).length && !(suggestion.ignore || []).length) return { applied: false, reason: 'ما لقيت قاعدة آمنة' };
  const old = readJson(p.rules, { version: 1, aliases: {}, ignore: [] });
  const next = mergeRules(old, suggestion);
  ensureDir(p.backups);
  const backup = path.join(p.backups, `rules-${Date.now()}.json`);
  writeJson(backup, old);
  writeJson(p.rules, next);
  let test;
  try { test = await runSelfTest(); }
  catch { writeJson(p.rules, old); return { applied: false, reason: 'تعذر التحقق؛ استعدت القواعد السابقة.' }; }
  if (test.code !== 0) {
    writeJson(p.rules, old);
    return { applied: false, reason: 'رفضت القاعدة لأن الاختبارات فشلت', test };
  }
  const reports = readJson(p.reports, []);
  const hit = reports.find(x => x.id === report.id);
  if (hit) { hit.status = 'learned'; hit.learned = suggestion; writeJson(p.reports, reports); }
  return { applied: true, rule: suggestion, test };
}

function rollback(context) {
  const p = paths(context); ensureDir(p.backups);
  const files = fs.readdirSync(p.backups).filter(x => x.endsWith('.json')).sort().reverse();
  if (!files.length) { writeJson(p.rules, { version: 1, aliases: {}, ignore: [] }); return false; }
  const old = readJson(path.join(p.backups, files[0]), { version: 1, aliases: {}, ignore: [] });
  writeJson(p.rules, old); return true;
}

module.exports = { paths, recordFailure, recordSuggestion, getStats, suggestRule, applySuggestion, rollback, parseLineNumber, localUrl };
