'use strict';

const http = require('http');
const https = require('https');

const MAX_RESPONSE_BYTES = 1024 * 1024;

function validateBaseUrl(value) {
  let url;
  try {
    url = new URL(String(value).trim());
  } catch {
    throw new Error('عنوان LM Studio غير صالح. استخدم مثلاً http://127.0.0.1:1234/v1');
  }

  const host = url.hostname.toLowerCase().replace(/^\[|\]$/g, '');
  if (!['http:', 'https:'].includes(url.protocol) || url.username || url.password || url.search || url.hash) {
    throw new Error('عنوان LM Studio يجب أن يبدأ بـ http أو https وألا يتضمن بيانات دخول أو معاملات.');
  }
  if (host !== 'localhost' && host !== '::1' && !/^127\./.test(host)) {
    throw new Error('رشيد يتصل بخادم محلي فقط. استخدم localhost أو 127.0.0.1 أو ::1 في إعداد LM Studio.');
  }
  url.pathname = url.pathname.replace(/\/+$/, '');
  return url;
}

function endpoint(base, path) {
  const url = validateBaseUrl(base);
  url.pathname += `/${String(path).replace(/^\/+/, '')}`;
  return url;
}

function serverError(status, raw) {
  let detail = '';
  try {
    const value = JSON.parse(raw);
    detail = value?.error?.message || value?.message || '';
  } catch {
    // A plain-text server error still has a useful HTTP status.
  }
  const suffix = detail ? `: ${String(detail).slice(0, 240)}` : '';
  return new Error(`ردّ LM Studio برمز HTTP ${status}${suffix}`);
}

function lmRequest(base, path, body, timeoutMs = 120000, signal) {
  return new Promise((resolve, reject) => {
    let url;
    try {
      url = endpoint(base, path);
    } catch (error) {
      reject(error);
      return;
    }

    const data = body == null ? null : Buffer.from(JSON.stringify(body), 'utf8');
    const library = url.protocol === 'https:' ? https : http;
    const request = library.request(url, {
      method: data ? 'POST' : 'GET',
      headers: data ? { 'Content-Type': 'application/json', 'Content-Length': data.length } : {},
      signal,
    }, response => {
      const chunks = [];
      let received = 0;
      response.on('data', chunk => {
        received += chunk.length;
        if (received > MAX_RESPONSE_BYTES) {
          request.destroy(new Error('رد LM Studio كبير جداً. أوقف الطلب لحماية المحرر.'));
          return;
        }
        chunks.push(chunk);
      });
      response.on('end', () => {
        const raw = Buffer.concat(chunks).toString('utf8');
        if (response.statusCode < 200 || response.statusCode >= 300) {
          reject(serverError(response.statusCode, raw));
          return;
        }
        try {
          resolve(JSON.parse(raw));
        } catch {
          reject(new Error('رد LM Studio ليس JSON صالحاً.'));
        }
      });
      response.on('error', reject);
    });

    const timer = setTimeout(() => request.destroy(new Error('انتهت مهلة الاتصال بـ LM Studio.')), timeoutMs);
    request.on('close', () => clearTimeout(timer));
    request.on('error', reject);
    if (data) request.write(data);
    request.end();
  });
}

async function pickModel(base, preferred = '', signal) {
  const response = await lmRequest(base, '/models', null, 6000, signal);
  if (!Array.isArray(response?.data)) {
    throw new Error('قائمة الموديلات من LM Studio غير صالحة.');
  }
  const ids = response.data
    .map(item => item && item.id)
    .filter(id => typeof id === 'string' && id && !/embed/i.test(id));
  if (preferred) {
    if (!ids.includes(preferred)) {
      throw new Error(`الموديل «${preferred}» غير موجود في LM Studio. تحقق من إعداد rasheed.model.`);
    }
    return preferred;
  }
  if (!ids.length) throw new Error('لا يوجد موديل محادثة محمّل في LM Studio.');
  return ids[0];
}

function completionText(response) {
  const content = response?.choices?.[0]?.message?.content;
  if (typeof content === 'string') return content;
  if (Array.isArray(content)) {
    return content.filter(part => part?.type === 'text' && typeof part.text === 'string')
      .map(part => part.text).join('\n');
  }
  return '';
}

module.exports = { validateBaseUrl, lmRequest, pickModel, completionText };
