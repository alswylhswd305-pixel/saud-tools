'use strict';
const vscode = require('vscode');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { translate, SENTENCES } = require('./translator');

let panel = null;
let panelDoc = null;
let diagnostics = null;

function isSteps(doc) {
  return doc && (doc.languageId === 'codesteps' || doc.fileName.endsWith('.steps'));
}

function updateDiagnostics(doc) {
  if (!isSteps(doc)) return;
  const { problems } = translate(doc.getText());
  diagnostics.set(doc.uri, problems.map((p) => {
    const line = doc.lineAt(Math.min(p.line - 1, doc.lineCount - 1));
    const d = new vscode.Diagnostic(
      line.range,
      p.hint ? `${p.message}\n${p.hint}` : p.message,
      p.severity === 'warning' ? vscode.DiagnosticSeverity.Warning : vscode.DiagnosticSeverity.Error,
    );
    d.source = 'CodeSteps';
    return d;
  }));
}

function esc(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

function panelHtml(doc) {
  const r = translate(doc.getText());
  const rows = r.lines.map((l) => `
    <tr><td class="n">${l.line}</td><td>${esc(l.source)}</td><td><code>${esc(l.python)}</code></td><td class="why">${esc(l.explain)}</td></tr>`).join('');
  const probs = r.problems.map((p) => `
    <li class="${p.severity}"><b>Line ${p.line}:</b> ${esc(p.message)}${p.hint ? `<br><span class="hint">${esc(p.hint)}</span>` : ''}</li>`).join('');
  return `<!DOCTYPE html><html><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline';">
<style>
 body{font-family:var(--vscode-font-family);color:var(--vscode-foreground);padding:8px 14px}
 table{border-collapse:collapse;width:100%;margin-bottom:14px}
 td,th{border-bottom:1px solid var(--vscode-panel-border);padding:5px 8px;text-align:left;vertical-align:top}
 th{font-weight:600}
 .n{opacity:.6;width:2em}.why{opacity:.85}
 code,pre{font-family:var(--vscode-editor-font-family)}
 pre{background:var(--vscode-textCodeBlock-background);padding:10px;border-radius:4px;overflow:auto}
 li.error{color:var(--vscode-errorForeground)} li.warning{color:var(--vscode-editorWarning-foreground)}
 .hint{opacity:.85}
</style></head><body>
<h3>Your steps → Python</h3>
${r.problems.length ? `<ul>${probs}</ul>` : '<p>✔ No problems.</p>'}
<table><tr><th>#</th><th>Your step</th><th>Python</th><th>Why</th></tr>${rows}</table>
<h3>Full Python code</h3>
<pre>${esc(r.python) || '(empty)'}</pre>
</body></html>`;
}

function showPanel() {
  const doc = activeStepsDoc();
  if (!doc) return;
  panelDoc = doc;
  if (!panel) {
    panel = vscode.window.createWebviewPanel('codestepsPython', 'CodeSteps: Python', vscode.ViewColumn.Beside, {});
    panel.onDidDispose(() => { panel = null; panelDoc = null; });
  }
  panel.webview.html = panelHtml(doc);
  panel.reveal(vscode.ViewColumn.Beside, true);
}

function activeStepsDoc() {
  const ed = vscode.window.activeTextEditor;
  if (!ed || !isSteps(ed.document)) {
    vscode.window.showWarningMessage('Open a .steps file first.');
    return null;
  }
  return ed.document;
}

function runSteps() {
  const doc = activeStepsDoc();
  if (!doc) return;
  const r = translate(doc.getText());
  const errors = r.problems.filter((p) => p.severity === 'error');
  if (errors.length) {
    vscode.window.showErrorMessage(`Fix ${errors.length} problem(s) first. See the red lines or the Problems panel.`);
    showPanel();
    return;
  }
  // Write the Python to a temp file. The .steps file is never changed.
  const base = path.basename(doc.fileName, path.extname(doc.fileName)) || 'steps';
  const out = path.join(os.tmpdir(), `codesteps_${base.replace(/[^\w-]/g, '_')}.py`);
  fs.writeFileSync(out, r.python, 'utf8');
  const python = vscode.workspace.getConfiguration('codesteps').get('pythonPath') || (process.platform === 'win32' ? 'python' : 'python3');
  let term = vscode.window.terminals.find((t) => t.name === 'CodeSteps');
  if (!term) term = vscode.window.createTerminal('CodeSteps');
  term.show(true);
  let cmd;
  if (process.platform === 'win32') {
    // PowerShell (the default) needs "&" before a quoted program path
    cmd = /\s/.test(python) ? `& "${python}" "${out}"` : `${python} "${out}"`;
  } else {
    cmd = `"${python}" "${out}"`;
  }
  term.sendText(cmd);
}

async function savePython() {
  const doc = activeStepsDoc();
  if (!doc) return;
  const r = translate(doc.getText());
  const def = doc.isUntitled ? undefined : vscode.Uri.file(doc.fileName.replace(/\.steps$/i, '') + '.py');
  const target = await vscode.window.showSaveDialog({ defaultUri: def, filters: { Python: ['py'] } });
  if (!target) return;
  if (target.fsPath === doc.fileName) {
    vscode.window.showErrorMessage('Pick a different file. Your .steps file will not be overwritten.');
    return;
  }
  fs.writeFileSync(target.fsPath, r.python, 'utf8');
  const err = r.problems.filter((p) => p.severity === 'error').length;
  vscode.window.showInformationMessage(err ? `Saved, but ${err} step(s) had problems and were left out.` : 'Python file saved.');
}

function showAllSteps() {
  const items = SENTENCES.map((s) => ({ label: s }));
  vscode.window.showQuickPick(items, { title: 'CodeSteps: steps you can write', placeHolder: 'Pick one to insert it' })
    .then((pick) => {
      const ed = vscode.window.activeTextEditor;
      if (pick && ed && isSteps(ed.document)) ed.insertSnippet(new vscode.SnippetString(pick.label.replace(/\$/g, '\\$')));
    });
}

function activate(context) {
  diagnostics = vscode.languages.createDiagnosticCollection('codesteps');
  context.subscriptions.push(
    diagnostics,
    vscode.commands.registerCommand('codesteps.showPython', showPanel),
    vscode.commands.registerCommand('codesteps.run', runSteps),
    vscode.commands.registerCommand('codesteps.savePython', savePython),
    vscode.commands.registerCommand('codesteps.showAllSteps', showAllSteps),
    vscode.workspace.onDidOpenTextDocument(updateDiagnostics),
    vscode.workspace.onDidChangeTextDocument((e) => {
      updateDiagnostics(e.document);
      if (panel && panelDoc && e.document === panelDoc) panel.webview.html = panelHtml(e.document);
    }),
    vscode.workspace.onDidCloseTextDocument((d) => diagnostics.delete(d.uri)),
  );
  vscode.workspace.textDocuments.forEach(updateDiagnostics);
}

function deactivate() {}

module.exports = { activate, deactivate };
