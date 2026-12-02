'use strict';
/*
 * CodeSteps translator: simple English steps -> Python.
 * No AI. Every sentence pattern is a fixed rule, so the same step
 * always gives the same Python line.
 */

const PY_KEYWORDS = new Set([
  'False', 'None', 'True', 'and', 'as', 'assert', 'async', 'await', 'break', 'class', 'continue',
  'def', 'del', 'elif', 'else', 'except', 'finally', 'for', 'from', 'global', 'if', 'import', 'in',
  'is', 'lambda', 'nonlocal', 'not', 'or', 'pass', 'raise', 'return', 'try', 'while', 'with', 'yield',
]);
const BUILTINS = new Set(['print', 'input', 'int', 'float', 'str', 'len', 'range', 'list', 'sum', 'min', 'max', 'round']);
const NAME_RE = /^[A-Za-z_][A-Za-z0-9_]*$/;

// Words allowed inside expressions/conditions -> Python operators (longest first).
const WORD_OPS = [
  [/\bremainder\s+of\s+([A-Za-z_][A-Za-z0-9_]*|\d+)\s+divided\s+by\s+([A-Za-z_][A-Za-z0-9_]*|\d+)/gi, ' $1 % $2 '],
  [/\bis\s+greater\s+than\s+or\s+equal\s+to\b/gi, ' >= '],
  [/\bis\s+less\s+than\s+or\s+equal\s+to\b/gi, ' <= '],
  [/\bis\s+more\s+than\b/gi, ' > '],
  [/\bis\s+greater\s+than\b/gi, ' > '],
  [/\bis\s+less\s+than\b/gi, ' < '],
  [/\bis\s+at\s+least\b/gi, ' >= '],
  [/\bis\s+at\s+most\b/gi, ' <= '],
  [/\bis\s+not\s+equal\s+to\b/gi, ' != '],
  [/\bis\s+equal\s+to\b/gi, ' == '],
  [/\bis\s+not\b/gi, ' != '],
  [/\bis\b/gi, ' == '],
  [/\bdivided\s+by\b/gi, ' / '],
  [/\bplus\b/gi, ' + '],
  [/\bminus\b/gi, ' - '],
  [/\btimes\b/gi, ' * '],
  [/\blength\s+of\s+([A-Za-z_][A-Za-z0-9_]*)/gi, ' len($1) '],
  [/\byes\b/gi, ' True '],
  [/\bno\b/gi, ' False '],
];

const SENTENCES = [
  'show <value>',
  'set <name> to <value>',
  'add <value> to <name>',
  'subtract <value> from <name>',
  'multiply <name> by <value>',
  'divide <name> by <value>',
  'ask "<question>" and save in <name>',
  'ask for a number "<question>" and save in <name>',
  'make an empty list called <name>',
  'put <value> into <name>',
  'if <condition>',
  'otherwise if <condition>',
  'otherwise',
  'repeat <number> times',
  'repeat while <condition>',
  'for each <name> in <list>',
  'stop the loop',
  'note: <text>',
];

/** Split a text into string-literal and code parts so word rules never touch text inside quotes. */
function splitStrings(text) {
  const parts = [];
  let i = 0;
  let buf = '';
  while (i < text.length) {
    const ch = text[i];
    if (ch === '"' || ch === "'") {
      if (buf) { parts.push({ str: false, text: buf }); buf = ''; }
      const end = text.indexOf(ch, i + 1);
      if (end === -1) return { parts, error: 'A text in quotes is not closed. Add the missing ' + ch };
      parts.push({ str: true, text: text.slice(i, end + 1) });
      i = end + 1;
      continue;
    }
    buf += ch;
    i += 1;
  }
  if (buf) parts.push({ str: false, text: buf });
  return { parts, error: null };
}

/**
 * Turn an English value/condition into a Python expression.
 * Returns {py, error, names}. `names` = bare words used as variables.
 */
function expr(text, ctx) {
  const raw = text.trim();
  if (!raw) return { py: '', error: 'A value is missing here.' };
  const { parts, error } = splitStrings(raw);
  if (error) return { py: '', error };
  const out = [];
  const used = [];
  for (const p of parts) {
    if (p.str) { out.push(p.text); continue; }
    let s = p.text;
    for (const [re, rep] of WORD_OPS) s = s.replace(re, rep);
    // keep `and`, `or`, `not` as Python words
    const tokens = s.match(/[A-Za-z_][A-Za-z0-9_]*|\d+(?:\.\d+)?|==|!=|>=|<=|[<>+\-*/%(),[\]]|\S/g) || [];
    for (const tok of tokens) {
      if (/^[A-Za-z_]/.test(tok)) {
        if (['and', 'or', 'not', 'True', 'False', 'len'].includes(tok)) { out.push(tok); continue; }
        const lower = tok.toLowerCase();
        if (['and', 'or', 'not'].includes(lower)) { out.push(lower); continue; }
        if (PY_KEYWORDS.has(tok)) return { py: '', error: `"${tok}" is a Python word and cannot be used as a name.` };
        used.push(tok);
        out.push(tok);
      } else if (/^[\d+\-*/%(),[\]<>=!]/.test(tok)) {
        out.push(tok);
      } else {
        return { py: '', error: `I don't understand "${tok}" here.` };
      }
    }
  }
  const py = joinTokens(out);
  for (const n of used) {
    if (!ctx.defined.has(n) && !BUILTINS.has(n)) {
      return {
        py, error: null,
        warning: `"${n}" has no value yet. Set it first (set ${n} to ...), or put it in quotes if you meant the text "${n}".`,
      };
    }
  }
  return { py, error: null };
}

function joinTokens(tokens) {
  let s = '';
  for (let i = 0; i < tokens.length; i++) {
    const t = tokens[i];
    const prev = tokens[i - 1];
    const tight = i === 0 || t === ')' || t === ']' || t === ',' || prev === '(' || prev === '[' ||
      (t === '(' && /^[A-Za-z_]/.test(prev || '')) || (t === '[' && /^[A-Za-z_\])]/.test(prev || ''));
    s += (tight ? '' : ' ') + t;
  }
  return s.replace(/,(?=\S)/g, ', ');
}

function checkName(name) {
  if (!NAME_RE.test(name)) return `"${name}" is not a valid name. Use letters, numbers and _ and start with a letter.`;
  if (PY_KEYWORDS.has(name)) return `"${name}" is a Python word. Pick another name.`;
  if (BUILTINS.has(name)) return `"${name}" is already used by Python. Pick another name, like my_${name}.`;
  return null;
}

/** Each rule: regex on the step (without indent) -> builder. */
const RULES = [
  {
    re: /^(?:note|#)\s*:?\s*(.*)$/i,
    build: (m) => ({ py: '# ' + m[1], explain: 'A note (comment). Python ignores lines that start with #.', comment: true }),
  },
  {
    re: /^show\s+(.+)$/i,
    build: (m, ctx) => {
      const e = expr(m[1], ctx);
      return { ...e, py: e.error ? '' : `print(${e.py})`, explain: 'print() shows a value on the screen.' };
    },
  },
  {
    re: /^ask\s+for\s+a\s+number\s+(".*?"|'.*?')\s+and\s+save\s+(?:it\s+)?in\s+(\S+)$/i,
    build: (m, ctx) => {
      const bad = checkName(m[2]);
      if (bad) return { error: bad };
      ctx.defined.add(m[2]);
      return {
        py: `${m[2]} = float(input(${m[1]}))`,
        explain: 'input() waits for the user to type. float() turns the typed text into a number.',
      };
    },
  },
  {
    re: /^ask\s+(".*?"|'.*?')\s+and\s+save\s+(?:it\s+)?in\s+(\S+)$/i,
    build: (m, ctx) => {
      const bad = checkName(m[2]);
      if (bad) return { error: bad };
      ctx.defined.add(m[2]);
      return { py: `${m[2]} = input(${m[1]})`, explain: 'input() shows the question and saves what the user types as text.' };
    },
  },
  {
    re: /^set\s+(\S+)\s+to\s+(.+)$/i,
    build: (m, ctx) => {
      const bad = checkName(m[1]);
      if (bad) return { error: bad };
      const e = expr(m[2], ctx);
      if (!e.error) ctx.defined.add(m[1]);
      return { ...e, py: e.error ? '' : `${m[1]} = ${e.py}`, explain: '= saves a value in a variable (a named box).' };
    },
  },
  {
    re: /^add\s+(.+?)\s+to\s+(\S+)$/i,
    build: (m, ctx) => updateOp(m[2], '+=', m[1], ctx, '+= adds to the value already in the variable.'),
  },
  {
    re: /^subtract\s+(.+?)\s+from\s+(\S+)$/i,
    build: (m, ctx) => updateOp(m[2], '-=', m[1], ctx, '-= takes away from the value already in the variable.'),
  },
  {
    re: /^multiply\s+(\S+)\s+by\s+(.+)$/i,
    build: (m, ctx) => updateOp(m[1], '*=', m[2], ctx, '*= multiplies the value in the variable.'),
  },
  {
    re: /^divide\s+(\S+)\s+by\s+(.+)$/i,
    build: (m, ctx) => updateOp(m[1], '/=', m[2], ctx, '/= divides the value in the variable. The result is a decimal number.'),
  },
  {
    re: /^make\s+an?\s+(?:empty\s+)?list\s+(?:called\s+|named\s+)?(\S+)$/i,
    build: (m, ctx) => {
      const bad = checkName(m[1]);
      if (bad) return { error: bad };
      ctx.defined.add(m[1]);
      return { py: `${m[1]} = []`, explain: '[] is an empty list. A list keeps many values in order.' };
    },
  },
  {
    re: /^put\s+(.+?)\s+into\s+(\S+)$/i,
    build: (m, ctx) => {
      if (!ctx.defined.has(m[2])) return { error: `There is no list called "${m[2]}" yet. First write: make an empty list called ${m[2]}` };
      const e = expr(m[1], ctx);
      return { ...e, py: e.error ? '' : `${m[2]}.append(${e.py})`, explain: '.append() adds a value to the end of a list.' };
    },
  },
  {
    re: /^otherwise\s+if\s+(.+?):?$/i,
    build: (m, ctx) => {
      const e = expr(m[1], ctx);
      return { ...e, py: e.error ? '' : `elif ${e.py}:`, explain: 'elif checks another condition when the one before was false.', opens: true, kind: 'elif' };
    },
  },
  {
    re: /^otherwise:?$/i,
    build: () => ({ py: 'else:', explain: 'else runs when none of the conditions above were true.', opens: true, kind: 'else' }),
  },
  {
    re: /^if\s+(.+?):?$/i,
    build: (m, ctx) => {
      const e = expr(m[1], ctx);
      return { ...e, py: e.error ? '' : `if ${e.py}:`, explain: 'if runs the indented lines below only when the condition is true.', opens: true, kind: 'if' };
    },
  },
  {
    re: /^repeat\s+while\s+(.+?):?$/i,
    build: (m, ctx) => {
      const e = expr(m[1], ctx);
      return { ...e, py: e.error ? '' : `while ${e.py}:`, explain: 'while repeats the indented lines as long as the condition stays true.', opens: true, kind: 'loop' };
    },
  },
  {
    re: /^repeat\s+(.+?)\s+times?:?$/i,
    build: (m, ctx) => {
      const e = expr(m[1], ctx);
      return { ...e, py: e.error ? '' : `for _ in range(${e.py}):`, explain: 'for ... in range(n) repeats the indented lines n times.', opens: true, kind: 'loop' };
    },
  },
  {
    re: /^for\s+each\s+(\S+)\s+in\s+(.+?):?$/i,
    build: (m, ctx) => {
      const bad = checkName(m[1]);
      if (bad) return { error: bad };
      const e = expr(m[2], ctx);
      if (!e.error) ctx.defined.add(m[1]);
      return { ...e, py: e.error ? '' : `for ${m[1]} in ${e.py}:`, explain: `for takes the items one by one and puts each in ${m[1]}.`, opens: true, kind: 'loop' };
    },
  },
  {
    re: /^stop\s+the\s+loop$/i,
    build: (m, ctx) => ctx.loopDepth > 0
      ? { py: 'break', explain: 'break leaves the loop right away.' }
      : { error: '"stop the loop" only works inside a repeat or for each.' },
  },
  {
    re: /^skip\s+to\s+the\s+next\s+round$/i,
    build: (m, ctx) => ctx.loopDepth > 0
      ? { py: 'continue', explain: 'continue skips the rest of this round and starts the next one.' }
      : { error: '"skip to the next round" only works inside a repeat or for each.' },
  },
];
SENTENCES.push('skip to the next round');

function updateOp(name, op, valueText, ctx, explain) {
  const bad = checkName(name);
  if (bad) return { error: bad };
  if (!ctx.defined.has(name)) return { error: `"${name}" has no value yet. First write: set ${name} to 0` };
  const e = expr(valueText, ctx);
  return { ...e, py: e.error ? '' : `${name} ${op} ${e.py}`, explain };
}

function distance(a, b) {
  const d = Array.from({ length: a.length + 1 }, (_, i) => [i]);
  for (let j = 1; j <= b.length; j++) d[0][j] = j;
  for (let i = 1; i <= a.length; i++) {
    for (let j = 1; j <= b.length; j++) {
      d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    }
  }
  return d[a.length][b.length];
}

function closestSentence(step) {
  const first = step.trim().split(/\s+/)[0].toLowerCase();
  let hits = SENTENCES.filter((s) => s.split(' ')[0] === first);
  if (!hits.length) {
    const firsts = [...new Set(SENTENCES.map((s) => s.split(' ')[0].replace(':', '')))];
    const near = firsts.filter((w) => distance(first, w) <= (w.length > 4 ? 2 : 1));
    hits = SENTENCES.filter((s) => near.includes(s.split(' ')[0].replace(':', '')));
  }
  return hits.length ? hits : null;
}

/**
 * Translate the whole steps text.
 * Returns { python, lines: [{line, source, python, explain}], problems: [{line, severity, message, hint}] }
 */
function translate(text) {
  const srcLines = text.replace(/\r\n?/g, '\n').split('\n');
  const ctx = { defined: new Set(), loopDepth: 0 };
  const lines = [];
  const problems = [];
  const pyOut = [];
  // stack of open blocks: {indent, kind, hasBody}
  const stack = [];
  let expectBody = null; // block opened on the previous code line

  srcLines.forEach((rawLine, idx) => {
    const lineNo = idx + 1;
    if (!rawLine.trim()) { pyOut.push(''); return; }
    if (/\t/.test(rawLine.match(/^\s*/)[0])) {
      problems.push({ line: lineNo, severity: 'error', message: 'Use spaces, not tabs, at the start of the line.' });
      return;
    }
    const indent = rawLine.match(/^ */)[0].length;
    const step = rawLine.trim();

    // close blocks that this line is not inside
    if (expectBody) {
      if (indent > expectBody.indent) {
        stack.push({ indent: expectBody.indent, kind: expectBody.kind, body: indent });
        if (expectBody.kind === 'loop') ctx.loopDepth += 1;
      } else {
        problems.push({
          line: expectBody.line, severity: 'error',
          message: 'This line needs at least one indented line under it.',
          hint: 'Put 4 spaces before the next step to place it inside.',
        });
        pyOut.push(' '.repeat(expectBody.pyIndent + 4) + 'pass  # empty block');
      }
      expectBody = null;
    }
    while (stack.length && indent <= stack[stack.length - 1].indent) {
      const b = stack.pop();
      if (b.kind === 'loop') ctx.loopDepth -= 1;
    }
    const top = stack[stack.length - 1];
    if (top && indent !== top.body) {
      problems.push({ line: lineNo, severity: 'error', message: 'The spaces at the start of this line do not match the lines above it.', hint: `Use ${top.body} spaces, like the line above.` });
      return;
    }
    if (!top && indent > 0) {
      problems.push({ line: lineNo, severity: 'error', message: 'This line has spaces at the start, but it is not inside an if, repeat or for each.', hint: 'Remove the spaces at the start.' });
      return;
    }

    const rule = RULES.find((r) => r.re.test(step));
    if (!rule) {
      const near = closestSentence(step);
      problems.push({
        line: lineNo, severity: 'error',
        message: `I don't know this step: "${step}"`,
        hint: near ? 'Did you mean: ' + near.join('  |  ') : 'See the list of steps with the command "CodeSteps: Show all steps".',
      });
      return;
    }
    const r = rule.build(step.match(rule.re), ctx);
    if (r.error) {
      problems.push({ line: lineNo, severity: 'error', message: r.error });
      return;
    }
    if ((r.kind === 'elif' || r.kind === 'else')) {
      const prev = lines.length ? lines[lines.length - 1] : null;
      const lastClosed = srcClosedKind(lines, indent);
      if (!lastClosed || !['if', 'elif'].includes(lastClosed)) {
        problems.push({ line: lineNo, severity: 'error', message: '"otherwise" must come right after an "if" block at the same level.' });
        void prev;
        return;
      }
    }
    if (r.warning) problems.push({ line: lineNo, severity: 'warning', message: r.warning });
    const pyIndent = stack.length * 4;
    pyOut.push(' '.repeat(pyIndent) + r.py);
    lines.push({ line: lineNo, source: step, python: r.py, explain: r.explain, indent, kind: r.kind || null });
    if (r.opens) expectBody = { indent, kind: r.kind, line: lineNo, pyIndent };
  });
  if (expectBody) {
    problems.push({ line: expectBody.line, severity: 'error', message: 'This line needs at least one indented line under it.', hint: 'Put 4 spaces before the next step to place it inside.' });
  }
  while (pyOut.length && pyOut[pyOut.length - 1] === '') pyOut.pop();
  return { python: pyOut.join('\n') + (pyOut.length ? '\n' : ''), lines, problems };
}

/** Kind of the last block-opening line at this indent, if nothing at the same indent came after it. */
function srcClosedKind(lines, indent) {
  for (let i = lines.length - 1; i >= 0; i--) {
    const l = lines[i];
    if (l.indent < indent) return null;
    if (l.indent === indent) return l.kind;
  }
  return null;
}

module.exports = { translate, SENTENCES };
