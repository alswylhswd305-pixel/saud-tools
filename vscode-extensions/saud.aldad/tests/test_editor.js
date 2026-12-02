'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const path = require('node:path');
const { EventEmitter } = require('node:events');

function editor(mode = 'stable') {
  const activity = { network: 0, edits: 0, runs: 0, messages: [] };
  const config = { learningMode: mode };
  const vscode = {
    workspace: {
      getConfiguration: () => ({ get: (k, fallback) => config[k] ?? fallback }),
      onDidChangeTextDocument: () => ({ dispose() {} }),
      applyEdit: async () => { activity.edits++; }
    }
  };
  const transport = {
    request(url, options, callback) {
      activity.network++;
      const req = new EventEmitter();
      req.write = () => {};
      req.destroy = error => req.emit('error', error);
      req.end = () => queueMicrotask(() => {
        const res = new EventEmitter();
        callback(res);
        res.emit('data', Buffer.from(JSON.stringify(url.pathname.endsWith('/models')
          ? { data: [{ id: 'local-test' }] }
          : { choices: [{ message: { content: 'راجع اسم الموضوع السابق.' } }] })));
        res.emit('end');
        req.emit('close');
      });
      return req;
    }
  };
  const module = { exports: {} };
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '..', 'rtlEditor.js'), 'utf8'), {
    require: name => name === 'vscode' ? vscode : ['http', 'https'].includes(name) ? transport : require(name),
    module, URL, Buffer, setTimeout, clearTimeout, queueMicrotask
  });
  const api = { runDad: async () => { activity.runs++; return { code: 0, out: '' }; } };
  const provider = new module.exports.DadEditorProvider({}, api);
  return { activity, provider, exports: module.exports };
}

test('stable editor analysis makes no AI request', async () => {
  const { activity, provider } = editor();
  await assert.rejects(provider.ask('احسب 2 زائد 3'), /التجريبي/);
  assert.equal(activity.network, 0);
  assert.equal(activity.runs, 0);
  assert.equal(activity.edits, 0);
});

test('experimental analysis returns advice without running or applying code', async () => {
  const { activity, provider } = editor('experimental');
  assert.equal(await provider.ask('احسب ماذا'), 'راجع اسم الموضوع السابق.');
  assert.equal(activity.network, 2);
  assert.equal(activity.runs, 0);
  assert.equal(activity.edits, 0);
});

test('editor message sends advisory response without modifying document', async () => {
  const { activity, provider } = editor('experimental');
  let receive;
  const doc = { getText: () => 'احسب ماذا', uri: { toString: () => 'test.dad' } };
  const panel = { onDidDispose() {}, webview: {
    cspSource: 'test:', postMessage: m => activity.messages.push(m),
    onDidReceiveMessage: cb => { receive = cb; }
  } };
  await provider.resolveCustomTextEditor(doc, panel);
  await receive({ type: 'ask', request: doc.getText(), line: 0 });
  assert.equal(activity.messages[0].advice, 'راجع اسم الموضوع السابق.');
  assert.equal(activity.messages[0].code, undefined);
  assert.equal(activity.edits, 0);
  assert.equal(activity.runs, 0);
});

test('generated webview script is valid JavaScript', () => {
  const { exports } = editor();
  const html = exports._html('testnonce', 'test:');
  const script = html.match(/<script nonce="testnonce">([\s\S]*?)<\/script>/)[1];
  assert.doesNotThrow(() => new vm.Script(script));
});

test('editor rejects nonlocal AI endpoint', () => {
  const { exports } = editor();
  assert.throws(() => exports._localUrl('https://example.com', '/models'), /localhost/);
  assert.equal(exports._localUrl('http://127.0.0.1:1234/v1', '/models').hostname, '127.0.0.1');
});

test('editor rejects a remote hostname that looks like loopback', () => {
  const { exports } = editor();
  assert.throws(() => exports._localUrl('http://127.example.com', '/models'), /localhost/);
  assert.throws(() => exports._localUrl('ftp://localhost', '/models'), /localhost/);
  assert.throws(() => exports._localUrl('http://user:password@localhost', '/models'), /localhost/);
});
