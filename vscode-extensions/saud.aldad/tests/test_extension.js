'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { randomUUID } = require('node:crypto');
const { EventEmitter } = require('node:events');
const { PassThrough } = require('node:stream');
const improvement = require('../improvement');
const manifest = require('../package.json');
const root = path.resolve(__dirname, '..');

function loadExtension(spawn) {
  const module = { exports: {} };
  vm.runInNewContext(fs.readFileSync(path.join(root, 'extension.js'), 'utf8'), {
    __dirname: root, module, process, setTimeout, clearTimeout,
    require: name => name === 'vscode'
      ? { workspace: { getConfiguration: () => ({ get: (key, fallback) => fallback }) } }
      : name === 'child_process' ? { spawn }
      : name === './improvement' ? improvement : require(name)
  });
  return module.exports;
}

function childProcess(callback) {
  const child = new EventEmitter();
  child.stdout = new PassThrough(); child.stderr = new PassThrough(); child.stdin = new PassThrough();
  child.kill = () => {};
  queueMicrotask(() => callback(child));
  return child;
}

function storage(t) {
  const folder = path.join(__dirname, 'extension-' + randomUUID());
  fs.mkdirSync(folder);
  t.after(() => {
    assert.equal(path.dirname(path.resolve(folder)), __dirname);
    fs.rmSync(folder, { recursive: true });
  });
  return { globalStorageUri: { fsPath: folder } };
}

test('release defaults to stable without automatic AI analysis or rule writes', () => {
  const properties = manifest.contributes.configuration.properties;
  assert.equal(manifest.version, '2.2.1');
  assert.equal(properties['dad.learningMode'].default, 'stable');
  assert.equal(properties['dad.autoAnalyzeErrors'].default, false);
  assert.equal(properties['dad.autoApplySafeRules'].default, false);
});

test('runtime child defaults to stable and preserves split UTF-8 characters', async () => {
  let options;
  const extension = loadExtension((cmd, args, supplied) => {
    options = supplied;
    return childProcess(child => {
      const bytes = Buffer.from('مرحبا');
      child.stdout.write(bytes.subarray(0, 1));
      child.stdout.end(bytes.subarray(1));
      child.emit('close', 0);
    });
  });
  const result = await extension._runDad(['selftest'], root);
  assert.equal(options.env.DAD_LEARNING_MODE, 'stable');
  assert.equal(result.out, 'مرحبا');
  assert.equal(result.code, 0);
});

test('extension replaces a Python traceback with an Arabic diagnostic', async () => {
  const extension = loadExtension(() => childProcess(child => {
    child.stderr.write('Traceback (most recent call last):\nSyntaxError: invalid syntax');
    child.emit('close', 1);
  }));
  const result = await extension._runDad(['check', 'x.dad'], root);
  assert.match(result.err, /تعذر/);
  assert.doesNotMatch(result.err, /Traceback|SyntaxError/);
});

test('extension preserves specific Arabic runtime errors', () => {
  const extension = loadExtension();
  const message = '⚠ السطر 3: لا يمكن القسمة على صفر.';
  assert.equal(extension._friendlyError(message), message);
});

test('process startup errors use Arabic rather than raw operating system errors', async () => {
  const extension = loadExtension(() => childProcess(child => {
    child.emit('error', Object.assign(new Error('spawn EPERM'), { code: 'EPERM' }));
  }));
  const result = await extension._runDad(['check', 'x.dad'], root);
  assert.equal(result.code, -1);
  assert.match(result.err, /تعذر بدء التشغيل/);
  assert.doesNotMatch(result.err, /EPERM/);
});

test('stable mode refuses local AI suggestions before any network operation', async () => {
  await assert.rejects(improvement.suggestRule({ source: 'احسب مجهول' }, {
    mode: 'stable', base: 'http://127.0.0.1:1/v1'
  }), /التجريبي/);
});

test('stable mode refuses direct learned-rule mutation', async t => {
  const context = storage(t);
  const rules = improvement.paths(context).rules;
  fs.writeFileSync(rules, '{"aliases":{},"ignore":[]}');
  const before = fs.readFileSync(rules, 'utf8');
  let checked = false;
  const result = await improvement.applySuggestion(context, {}, { aliases: { زد: 'زائد' } }, async () => {
    checked = true; return { code: 0 };
  });
  assert.equal(result.applied, false);
  assert.equal(checked, false);
  assert.equal(fs.readFileSync(rules, 'utf8'), before);
});

test('analysis proposal persists for review without changing active rules', t => {
  const context = storage(t);
  const paths = improvement.paths(context);
  fs.writeFileSync(paths.rules, '{"aliases":{},"ignore":[]}');
  const before = fs.readFileSync(paths.rules, 'utf8');
  const report = improvement.recordFailure(context, '', 'خطأ', '2.2.1');
  const suggestion = { aliases: { زد: 'زائد' }, ignore: [], reason: 'اقتراح' };
  improvement.recordSuggestion(context, report, suggestion);
  assert.deepEqual(improvement.getStats(context).latest.suggestion, suggestion);
  assert.equal(fs.readFileSync(paths.rules, 'utf8'), before);
});

for (const thrown of [false, true]) {
  test('experimental rule verification ' + (thrown ? 'exception' : 'failure') + ' restores old rules', async t => {
    const context = storage(t);
    const rules = improvement.paths(context).rules;
    const old = { version: 1, aliases: {}, ignore: [] };
    fs.writeFileSync(rules, JSON.stringify(old));
    const result = await improvement.applySuggestion(context, {}, { aliases: { زد: 'زائد' } }, async () => {
      if (thrown) throw new Error('verification failed');
      return { code: 1 };
    }, { mode: 'experimental' });
    assert.equal(result.applied, false);
    assert.deepEqual(JSON.parse(fs.readFileSync(rules, 'utf8')), old);
  });
}

for (const host of ['localhost', '127.0.0.1', '[::1]']) {
  test('local analyzer accepts loopback host ' + host, () => {
    assert.equal(improvement.localUrl('http://' + host + ':1234/v1', '/models').pathname, '/v1/models');
  });
}

for (const url of ['http://127.remote.example/v1', 'https://example.org/v1', 'file://localhost/v1', 'http://user:password@localhost/v1']) {
  test('local analyzer refuses nonlocal or invalid URL ' + url, () => {
    assert.throws(() => improvement.localUrl(url, '/models'), /المحلي فقط/);
  });
}
