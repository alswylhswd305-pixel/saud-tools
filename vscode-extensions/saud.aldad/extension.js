'use strict';
// الضاد — برمجة عربية طبيعية، بمحرك محلي مرفق مع الإضافة.
const vscode = require('vscode');
const cp = require('child_process');
const path = require('path');
const fs = require('fs');
const improvement = require('./improvement');

let EXT_CONTEXT = null;
let LEARNED_RULES_PATH = '';
let DIAGNOSTICS = null;
let ANALYZING = false;

const DATA = JSON.parse(fs.readFileSync(path.join(__dirname, 'dictionary.json'), 'utf8'));
const DAD_PY = path.join(__dirname, 'dad.py');
const WORD = /[\p{L}_][\p{L}\p{N}_]*/u;
const CORE_WORDS = new Set(['قل','اسأل','احسب','حول','إذا','وإلا','كرر','لكل','دالة','أرجع','ارسم']);

const SNIPPETS = [
  ['احسب', 'حساب بكلام طبيعي', 'احسب(${1:خمس بيضات وسعر البيضة دينارين})\nقل(الناتج)'],
  ['حول', 'تحويل وحدات', 'حول(${1:2 كيلو إلى جرام})\nقل(الناتج)'],
  ['قل', 'اعرض كلام أو نتيجة', 'قل(${1:هلا والله})'],
  ['اسأل', 'اسأل واحفظ الجواب', 'اسأل(${1:كم عمرك})\nقل(${2:العمر})'],
  ['إذا(', 'شرط بكلام طبيعي', 'إذا(${1:العمر أكبر من 18})\n\tقل(${2:بالغ})\nوإلا\n\tقل(${3:قاصر})'],
  ['كرر(', 'تكرار بكلام طبيعي', 'كرر(${1:قل مرحبا خمس مرات})'],
  ['ارسم(', 'رسم مشهد مباشر', 'ارسم(${1:سفينة في البحر واسمها سعود})'],
  ['احفظ', 'احفظ في ملف', 'احفظ(${1:الناتج} في ${2:نتيجة.txt})'],
  ['افتح', 'اقرأ ملف', 'افتح(${1:ملف.txt})\nقل(المحتوى)'],
  ['ارسم', 'رسم محلي مباشر', 'ارسم ${1:بيت على البحر وشمس}'],
  ['كرر', 'كرر عدد مرات', 'كرر ${1:٣} مرات:\n\tقل ${2:«هلا»}'],
  ['لكل', 'حلقة تمر على كل عنصر', 'لكل ${1:عنصر} في ${2:قائمة_العناصر}:\n\t${3:اطبع(${1:عنصر})}'],
  ['لكل_رقم', 'حلقة بأرقام', 'لكل ${1:ر} في مدى(${2:١٠}):\n\t${3:اطبع(${1:ر})}'],
  ['إذا', 'شرط', 'إذا ${1:العمر} ${2:أكبر_من} ${3:١٨}:\n\t${4:قل «بالغ»}'],
  ['إذا_وإلا', 'شرط مع بديل', 'إذا ${1:الشرط}:\n\t${2:تجاوز}\nوإلا:\n\t${3:تجاوز}'],
  ['طالما', 'تكرار طالما الشرط صحيح', 'طالما ${1:الشرط}:\n\t${2:تجاوز}'],
  ['دالة', 'عرّف دالة', 'دالة ${1:اسم_الدالة}(${2}):\n\t${3:تجاوز}'],
  ['صنف', 'عرّف صنف', 'صنف ${1:اسم}:\n\tدالة __init__(نفسه، ${2:قيمة}):\n\t\tنفسه.${2:قيمة} = ${2:قيمة}'],
  ['حاول', 'جرّب بدون ما يطيح البرنامج', 'حاول:\n\t${1:تجاوز}\nعند_خطأ استثناء باسم خ:\n\tاطبع("صار خطأ:"، خ)'],
  ['ملف_قراءة', 'اقرأ ملف كامل', 'مع افتح("${1:ملف.txt}"، ترميز="utf-8") باسم م:\n\t${2:النص} = م.اقرأ()'],
  ['ملف_أسطر', 'اقرأ ملف سطر سطر', 'مع افتح("${1:ملف.txt}"، ترميز="utf-8") باسم م:\n\tلكل ${2:سطر} في م:\n\t\t${3:اطبع(${2:سطر}.قص())}'],
  ['ملف_كتابة', 'اكتب في ملف', 'مع افتح("${1:ناتج.txt}"، "w"، ترميز="utf-8") باسم م:\n\tم.اكتب(${2:"نص"})'],
  ['قاموس_جديد', 'قاموس مفتاح وقيمة', '${1:أسماء} = {${2:"Lu Bu": "لو بو"}}'],
  ['قائمة_جديدة', 'قائمة', '${1:العناصر} = [${2}]'],
  ['اسأل', 'سؤال طبيعي مختصر', 'اسأل «${1:سؤالك؟}» في ${2:الجواب}'],
  ['سؤال', 'الطريقة القديمة ما زالت تعمل', '${1:الجواب} = أدخل("${2:سؤالك؟ }")'],
  ['رئيسي', 'نقطة بداية البرنامج', 'دالة رئيسي():\n\t${1:تجاوز}\n\n\nإذا __name__ == "__main__":\n\tرئيسي()'],
  ['نرد', 'مثال: رقم عشوائي', 'استورد عشوائي\n${1:س} = عشوائي.عدد_عشوائي(١، ٦)\nاطبع("النرد:"، ${1:س})'],
];

// ------------------------------------------------------------------ python
function candidates() {
  const custom = String(vscode.workspace.getConfiguration('dad').get('python') || '').trim();
  return custom ? [[custom, []]] : [['python', []], ['py', ['-3']], ['python3', []]];
}

function friendlyError(value) {
  const text = String(value || '');
  // حماية أخيرة إذا أخفق المفسر نفسه قبل الوصول إلى رسائل الضاد.
  if (/Traceback \(most recent call last\)|^\s*(?:\w*Error|\w*Exception):/m.test(text)) {
    return 'تعذر تشغيل هذه الخطوة. راجع الجملة والقيم المستخدمة.';
  }
  return text;
}

function runDad(args, cwd, input) {
  return new Promise(resolve => {
    const tries = candidates(); let i = 0;
    const next = () => {
      if (i >= tries.length) return resolve({ code: -1, out: '', err: 'ما لقيت Python في جهازك. ثبّته من python.org وفعّل «Add python.exe to PATH».' });
      const [cmd, pre] = tries[i++];
      let out = '', err = '', done = false;
      const child = cp.spawn(cmd, [...pre, DAD_PY, ...args], { cwd, windowsHide: true,
        env: Object.assign({}, process.env, { PYTHONIOENCODING: 'utf-8', PYTHONUTF8: '1',
          DAD_LM_BASE: String(vscode.workspace.getConfiguration('dad').get('lmStudioUrl') || 'http://127.0.0.1:1234/v1'),
          DAD_MODEL: String(vscode.workspace.getConfiguration('dad').get('model') || ''),
          DAD_LEARNED_RULES: LEARNED_RULES_PATH,
          DAD_LEARNING_MODE: String(vscode.workspace.getConfiguration('dad').get('learningMode') || 'stable'),
          DAD_SAFE_FILES: vscode.workspace.getConfiguration('dad').get('safeFiles', true) ? '1' : '0' }) });
      const timer = setTimeout(() => { if (!done) { child.kill(); err += '\nتوقف البرنامج لأنه أخذ أكثر من ٥ دقائق.'; } }, 300000);
      child.stdout.setEncoding('utf8'); child.stderr.setEncoding('utf8');
      child.stdout.on('data', d => { out += d; if (out.length > 200000) { err = 'توقف البرنامج لأن المخرجات تجاوزت الحد المسموح.'; child.kill(); } });
      child.stderr.on('data', d => { err += d; });
      child.stdin.on('error', () => {}); // المفسر قد يرفض البرنامج قبل قراءة الأجوبة.
      child.on('error', e => { done = true; clearTimeout(timer); if (e.code === 'ENOENT') next(); else resolve({ code: -1, out, err: 'تعذر بدء التشغيل. تأكد من مسار المفسر والملف.' }); });
      child.on('close', code => {
        if (done) return; done = true; clearTimeout(timer);
        err = friendlyError(err);
        const result = { code, out, err }; resolve(result);
        if (code !== 0 && args[0] === 'run' && args[1] && EXT_CONTEXT) {
          handleFailure(args[1], err).catch(() => {});
        }
      });
      if (input !== undefined) { child.stdin.end(input, 'utf8'); } else { child.stdin.end(); }
    };
    next();
  });
}

// ------------------------------------------------------------------ مختبر التحسين والرجوع للوضع المستقر
function extensionVersion() {
  try { return JSON.parse(fs.readFileSync(path.join(__dirname, 'package.json'), 'utf8')).version || ''; } catch { return ''; }
}

async function handleFailure(file, err) {
  if (!EXT_CONTEXT || ANALYZING) return;
  const report = improvement.recordFailure(EXT_CONTEXT, file, err, extensionVersion());
  const cfg = vscode.workspace.getConfiguration('dad');
  if (!cfg.get('autoAnalyzeErrors', false) || cfg.get('learningMode', 'stable') !== 'experimental') return;
  ANALYZING = true;
  try {
    const suggestion = await improvement.suggestRule(report, {
      base: cfg.get('lmStudioUrl') || 'http://127.0.0.1:1234/v1', model: cfg.get('model') || '', mode: 'experimental'
    });
    if (!Object.keys(suggestion.aliases || {}).length && !(suggestion.ignore || []).length) return;
    improvement.recordSuggestion(EXT_CONTEXT, report, suggestion);
    vscode.window.showInformationMessage('الضاد حفظت اقتراح تحسين محلي للمراجعة في مركز التحسين.');
  } catch {
    // LM Studio اختياري. الخطأ يظل محفوظ محلياً حتى لو الموديل مو شغال.
  } finally { ANALYZING = false; }
}

function updateDiagnostics(doc, res) {
  if (!DIAGNOSTICS || !doc) return;
  DIAGNOSTICS.delete(doc.uri);
  if (res.code === 0) return;
  const n = improvement.parseLineNumber(res.err) || 1;
  const line = Math.min(Math.max(0, n - 1), Math.max(0, doc.lineCount - 1));
  const r = doc.lineAt(line).range;
  const msg = String(res.err || 'خطأ في الضاد').replace(/^\s+|\s+$/g, '').slice(0, 1000);
  const d = new vscode.Diagnostic(r, msg, vscode.DiagnosticSeverity.Error);
  d.source = 'الضاد'; DIAGNOSTICS.set(doc.uri, [d]);
}

async function showImprovementCenter() {
  if (!EXT_CONTEXT) return;
  const st = improvement.getStats(EXT_CONTEXT);
  const cfg = vscode.workspace.getConfiguration('dad');
  const mode = cfg.get('learningMode', 'stable') === 'experimental' ? 'تجريبي' : 'مستقر';
  const text = `# مركز تحسين الضاد\n\n` +
    `- الوضع الحالي: **${mode}**\n- تقارير الأخطاء المحفوظة محلياً: **${st.reports}**\n` +
    `- أخطاء لم تتحول لقاعدة بعد: **${st.unresolved}**\n- مرادفات متعلمة: **${st.aliases}**\n- كلمات حشو متعلمة: **${st.ignore}**\n\n` +
    `## آخر خطأ\n${st.latest ? '```\n' + (st.latest.source || '') + '\n\n' + (st.latest.error || '') + '\n```' : 'ما في أخطاء محفوظة.'}\n\n` +
    `## اقتراح للمراجعة\n${st.latest?.suggestion ? JSON.stringify(st.latest.suggestion, null, 2) : 'لا يوجد اقتراح محفوظ.'}\n\n` +
    `> كل البيانات محلية على جهازك. الذكاء يحلل الأخطاء ويقترح فقط في الوضع التجريبي؛ لا يغير الكود أو القواعد تلقائياً.\n`;
  const doc = await vscode.workspace.openTextDocument({ content: text, language: 'markdown' });
  vscode.window.showTextDocument(doc, { preview: true, viewColumn: vscode.ViewColumn.Beside });
}

async function chooseLearningMode() {
  const cfg = vscode.workspace.getConfiguration('dad');
  const pick = await vscode.window.showQuickPick([
    { label: 'تجريبي — استخدم القواعد المتعلمة', value: 'experimental' },
    { label: 'مستقر — تجاهل كل القواعد المتعلمة', value: 'stable' }
  ], { title: 'وضع الضاد' });
  if (!pick) return;
  await cfg.update('learningMode', pick.value, vscode.ConfigurationTarget.Global);
  vscode.window.showInformationMessage(pick.value === 'stable' ? 'الضاد رجعت للوضع المستقر.' : 'الضاد تستخدم القواعد التجريبية الآمنة.');
}

async function rollbackLearning() {
  if (!EXT_CONTEXT) return;
  const ok = improvement.rollback(EXT_CONTEXT);
  const test = await runDad(['selftest'], __dirname);
  vscode.window.showInformationMessage(`${ok ? 'رجعت آخر قواعد الضاد السابقة.' : 'مسحت القواعد التجريبية.'} ${String(test.out || '').trim()}`);
}

// ------------------------------------------------------------------ answers for the program's questions
async function collectAnswers(file) {
  // يسأل dad.py عن أسئلة البرنامج، ويفتح مربع لكل سؤال وعنوانه السؤال نفسه
  let qs = [];
  try { const r = await runDad(['questions', file], path.dirname(file)); qs = JSON.parse((r.out || '[]').trim() || '[]'); } catch { qs = []; }
  if (!qs.length) return '';
  const answers = [];
  for (let i = 0; i < qs.length; i++) {
    const a = await vscode.window.showInputBox({ title: qs[i] || 'سؤال', prompt: qs.length > 1 ? `سؤال ${i + 1} من ${qs.length}` : 'اكتب جوابك واضغط Enter',
      ignoreFocusOut: true });
    if (a === undefined) return undefined;
    answers.push(a);
  }
  return answers.join('\n') + '\n';
}

// ------------------------------------------------------------------ images from «ارسم»
function extractImages(out, cwd) {
  const images = []; const lines = [];
  for (const line of String(out || '').split(/\r?\n/)) {
    const m = line.match(/^@@DAD_IMAGE@@(.+)$/);
    if (!m) { lines.push(line); continue; }
    const p = path.isAbsolute(m[1].trim()) ? m[1].trim() : path.join(cwd || '', m[1].trim());
    try { images.push({ path: p, name: path.basename(p), src: 'data:image/svg+xml;base64,' + fs.readFileSync(p).toString('base64') }); }
    catch { lines.push('تعذر فتح الرسمة: ' + p); }
  }
  return { text: lines.join('\n'), images };
}

// ------------------------------------------------------------------ output panel (clear Arabic)
let panel = null;
function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'); }
function showOutput(title, res, ms) {
  if (!panel) {
    panel = vscode.window.createWebviewPanel('dadOutput', 'مخرجات الضاد', { viewColumn: vscode.ViewColumn.Beside, preserveFocus: true }, { enableScripts: false });
    panel.onDidDispose(() => { panel = null; });
  }
  const ok = res.code === 0;
  const ex = extractImages(res.out, res.cwd);
  const lines = ex.text.replace(/\s+$/, '');
  const imgs = ex.images.map(i => `<figure><img src="${i.src}" alt="${esc(i.name)}"><figcaption>${esc(i.name)}</figcaption></figure>`).join('');
  panel.webview.html = `<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:;">
<style>figure{margin:12px 0}img{max-width:100%;max-height:60vh;border-radius:8px;display:block}figcaption{font-size:12px;opacity:.7}body{font-family:var(--vscode-font-family),"Segoe UI",Tahoma,sans-serif;font-size:15px;line-height:1.8;padding:14px 18px;color:var(--vscode-foreground)}
h3{margin:0 0 4px;font-size:14px}.meta{color:var(--vscode-descriptionForeground);font-size:12px;margin-bottom:12px}
.out{white-space:pre-wrap;unicode-bidi:plaintext;background:var(--vscode-textCodeBlock-background);padding:12px 14px;border-radius:6px;min-height:40px}
.err{white-space:pre-wrap;unicode-bidi:plaintext;color:var(--vscode-errorForeground);margin-top:12px;padding:10px 14px;border-inline-start:3px solid var(--vscode-errorForeground)}
.ok{color:var(--vscode-testing-iconPassed)}.fix{white-space:pre-wrap;color:var(--vscode-textLink-foreground);margin-top:10px;font-size:14px}</style></head><body>
<h3>${esc(title)}</h3><div class="meta">${ok ? '<span class="ok">✓ اشتغل</span>' : 'فيه مشكلة'} · ${ms} ms</div>
<div class="out">${lines ? esc(lines) : (imgs ? '' : '<span class="meta">ما طبع البرنامج شي.</span>')}</div>${imgs}
${(() => { const L = String(res.err || '').split(/\r?\n/); const fx = L.filter(l => l.startsWith('✎')); const er = L.filter(l => !l.startsWith('✎')).join('\n').trim();
  return (fx.length ? `<div class="fix">${esc(fx.join('\n'))}</div>` : '') + (er ? `<div class="err">${esc(er)}</div>` : ''); })()}</body></html>`;
  panel.reveal(vscode.ViewColumn.Beside, true);
}

async function runFile() {
  const ed = vscode.window.activeTextEditor;
  if (!ed || ed.document.languageId !== 'dad') return vscode.window.showInformationMessage('افتح ملف .ضاد أولاً.');
  const doc = ed.document;
  if (doc.isUntitled) { vscode.window.showInformationMessage('احفظ الملف أولاً باسم ينتهي بـ .ضاد'); return vscode.commands.executeCommand('workbench.action.files.saveAs'); }
  await doc.save();
  const input = await collectAnswers(doc.fileName);
  if (input === undefined) return;
  const t0 = Date.now();
  const res = await vscode.window.withProgress({ location: vscode.ProgressLocation.Window, title: 'الضاد يشغّل…' },
    () => runDad(['run', doc.fileName], path.dirname(doc.fileName), input));
  res.cwd = path.dirname(doc.fileName);
  updateDiagnostics(doc, res);
  showOutput(path.basename(doc.fileName), res, Date.now() - t0);
}

async function convert(cmd, lang) {
  const ed = vscode.window.activeTextEditor; if (!ed) return;
  const doc = ed.document;
  const tmp = path.join(require('os').tmpdir(), 'dad_view' + (cmd === 'read' ? '.py' : '.ضاد'));
  fs.writeFileSync(tmp, doc.getText(), 'utf8');
  const res = await runDad([cmd === 'read' ? 'read' : 'show', tmp], path.dirname(tmp));
  if (res.code !== 0) return vscode.window.showErrorMessage('الضاد: ' + (res.err || 'تعذر التحويل'));
  const nd = await vscode.workspace.openTextDocument({ content: res.out, language: lang });
  vscode.window.showTextDocument(nd, { viewColumn: vscode.ViewColumn.Beside, preview: true });
}

// ------------------------------------------------------------------ writing help
function items(doc, pos) {
  const range = doc.getWordRangeAtPosition(pos, WORD);
  const start = range ? range.start : pos;
  const before = doc.lineAt(pos.line).text.slice(0, start.character);
  const afterDot = /\.\s*$/.test(before);
  const list = afterDot ? DATA.methods : DATA.words;
  const out = list.map(w => {
    const it = new vscode.CompletionItem({ label: w.ar, description: w.en }, w.kind === 'keyword' ? vscode.CompletionItemKind.Keyword : vscode.CompletionItemKind.Function);
    it.documentation = new vscode.MarkdownString(`**${w.ar}** = \`${w.en}\`\n\n${w.desc}`);
    it.sortText = (CORE_WORDS.has(w.ar) ? '0' : (w.kind === 'keyword' ? '1' : '2')) + w.ar; if (range) it.range = range;
    return it;
  });
  if (!afterDot) for (const [label, detail, body] of SNIPPETS) {
    const it = new vscode.CompletionItem({ label, description: 'قالب: ' + detail }, vscode.CompletionItemKind.Snippet);
    it.insertText = new vscode.SnippetString(body); it.sortText = '0' + label; if (range) it.range = range;
    it.documentation = new vscode.MarkdownString().appendCodeblock(body.replace(/\$\{\d+:?([^}]*)\}/g, '$1').replace(/\t/g, '    '), 'dad');
    out.push(it);
  }
  return out;
}

function hover(doc, pos) {
  const r = doc.getWordRangeAtPosition(pos, WORD); if (!r) return;
  const w = doc.getText(r);
  const before = doc.lineAt(pos.line).text.slice(0, r.start.character);
  const hit = (/\.\s*$/.test(before) ? DATA.methods : DATA.words).find(x => x.ar === w);
  if (!hit) return;
  return new vscode.Hover(new vscode.MarkdownString(`**${hit.ar}** ← \`${hit.en}\`\n\n${hit.desc}`), r);
}

async function newFile() {
  // one click: create Documents/الضاد/برنامج_N.ضاد and open it in the right-to-left editor
  const dir = path.join(require('os').homedir(), 'Documents', 'الضاد');
  fs.mkdirSync(dir, { recursive: true });
  let n = 1; while (fs.existsSync(path.join(dir, `برنامج_${n}.ضاد`))) n++;
  const file = path.join(dir, `برنامج_${n}.ضاد`);
  fs.writeFileSync(file, 'قل(هلا والله)\nاحسب(خمس بيضات وسعر البيضة دينارين)\nقل(الناتج)\nارسم(سفينة في البحر واسمها سعود)\n', 'utf8');
  await vscode.commands.executeCommand('vscode.openWith', vscode.Uri.file(file), 'dad.rtlEditor');
}

function activate(context) {
  EXT_CONTEXT = context;
  const p = improvement.paths(context); LEARNED_RULES_PATH = p.rules;
  improvement.getStats(context);
  DIAGNOSTICS = vscode.languages.createDiagnosticCollection('dad');
  context.subscriptions.push(DIAGNOSTICS);
  const sel = { language: 'dad' };
  const item = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Left, 1000);
  item.text = '$(sparkle) الضاد'; item.tooltip = 'افتح ملف ضاد جديد'; item.command = 'dad.newFile'; item.show();
  context.subscriptions.push(item);
  const lab = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Left, 999);
  lab.text = '$(beaker) الضاد: تحسين'; lab.tooltip = 'الوضع التجريبي/المستقر وذاكرة الأخطاء'; lab.command = 'dad.learningMode'; lab.show();
  context.subscriptions.push(lab);
  const { DadEditorProvider } = require('./rtlEditor');
  context.subscriptions.push(vscode.window.registerCustomEditorProvider('dad.rtlEditor',
    new DadEditorProvider(context, { DATA, SNIPPETS, runDad, extractImages, collectAnswers }), { webviewOptions: { retainContextWhenHidden: true } }));
  context.subscriptions.push(
    vscode.commands.registerCommand('dad.run', runFile),
    vscode.commands.registerCommand('dad.toPython', () => convert('show', 'python')),
    vscode.commands.registerCommand('dad.readArabic', () => convert('read', 'dad')),
    vscode.commands.registerCommand('dad.newFile', newFile),
    vscode.commands.registerCommand('dad.improvementCenter', showImprovementCenter),
    vscode.commands.registerCommand('dad.learningMode', chooseLearningMode),
    vscode.commands.registerCommand('dad.rollbackLearning', rollbackLearning),
    vscode.languages.registerCompletionItemProvider(sel, { provideCompletionItems: items }, '.'),
    vscode.languages.registerHoverProvider(sel, { provideHover: hover }));
}
function deactivate() {}
module.exports = { activate, deactivate, _collectAnswers: collectAnswers, _DATA: DATA, _SNIPPETS: SNIPPETS, _extractImages: extractImages,
  _runDad: runDad, _friendlyError: friendlyError };
