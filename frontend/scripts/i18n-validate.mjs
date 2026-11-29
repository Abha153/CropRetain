import fs from 'fs';
import path from 'path';

// Run from frontend/:  npm run i18n:validate
// Exit code 1 when anything is reported (CI runs this as informational).
//
// Three groups of findings, reported separately so unrelated pre-existing
// translation debt does not hide a real regression:
//   1. KEYS USED IN CODE  - t('some.key') that has no entry in en.json (a bug).
//   2. LOCALE DEBT        - locale files vs en.json: missing / extra / empty /
//                           still-English values.
//   3. HARDCODED UI TEXT  - user-facing literals in JSX that bypass t().

const root = process.cwd();
const srcDir = path.join(root, 'src');
const localeDir = path.join(srcDir, 'i18n', 'translations');
const files = fs.readdirSync(localeDir).filter(f => f.endsWith('.json')).sort();
const english = JSON.parse(fs.readFileSync(path.join(localeDir, 'en.json'), 'utf8'));
const localeCodes = files.map(f => f.replace(/\.json$/, ''));

// ---------------------------------------------------------------------------
// 2. Locale debt
// ---------------------------------------------------------------------------

// Keys whose value is legitimately identical to English in every language
// (data-source labels, crop names that are used verbatim, ...).
const allowlist = new Set([
  'weather.demoDisclaimer',
  'dashboard.sourceDemo',
  'dashboard.sourceGovt',
  'market.sourceDemoData',
  'market.sourceGovernmentMandi',
  'market.sourceDistrictReference',
  'market.demoDataSummary',
  'market.mixedDataNote',
  'auth.crop.tomato',
  'auth.crop.onion',
  'auth.crop.potato',
  'auth.crop.wheat',
  'auth.crop.paddyRice',
  'auth.crop.maize',
  'auth.crop.soybean',
  'auth.crop.chanaGram',
  'auth.crop.groundnut',
  'auth.crop.mustard',
  'auth.crop.sugarcane',
  'ui.market',
]);

// A value that is identical to English only counts as "untranslated" when it
// contains at least one ordinary English word. Acronyms (GST, CIN, AI), brand
// names (CropRetain), placeholders (name@example.com, +91 ...), and numbers
// have no translation, so copying them is correct, not debt.
function hasTranslatableEnglishWord(value) {
  if (typeof value !== 'string') return false;
  const stripped = value.replace(/\{[^}]*\}/g, ' ').replace(/\S+@\S+/g, ' ');
  const words = stripped.match(/[A-Za-z]+/g) || [];
  return words.some(w => /^[A-Za-z][a-z]{2,}$/.test(w) || /^[A-Z][a-z]{2,}$/.test(w));
}

const localeIssues = [];
const localeData = {};
for (const file of files) {
  const code = file.replace(/\.json$/, '');
  const data = JSON.parse(fs.readFileSync(path.join(localeDir, file), 'utf8'));
  localeData[code] = data;
  const keys = Object.keys(data);
  const missing = Object.keys(english).filter(key => !(key in data));
  const extra = keys.filter(key => !(key in english));
  const englishCopies = Object.entries(english)
    .filter(([key, val]) => key in data && data[key] === val && code !== 'en'
      && !allowlist.has(key) && hasTranslatableEnglishWord(val))
    .map(([key]) => key);
  const emptyValues = Object.entries(data)
    .filter(([, value]) => typeof value === 'string' && (value.trim() === '' || value === 'TODO'))
    .map(([key]) => key);
  if (missing.length) localeIssues.push({ type: 'missing', file: code, details: missing });
  if (extra.length) localeIssues.push({ type: 'extra', file: code, details: extra });
  if (englishCopies.length) localeIssues.push({ type: 'english-copy', file: code, details: englishCopies });
  if (emptyValues.length) localeIssues.push({ type: 'empty', file: code, details: emptyValues });
}

// ---------------------------------------------------------------------------
// Source scanning
// ---------------------------------------------------------------------------

const jsFiles = [];
function walk(dir) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    if (entry.name === 'node_modules' || entry.name === 'dist') continue;
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) walk(full);
    else if (/\.(jsx|js|ts|tsx)$/.test(entry.name) && !/\.(test|spec)\./.test(entry.name)) jsFiles.push(full);
  }
}
walk(srcDir);

// Blank out comments but keep every newline so reported line numbers match.
function stripComments(text) {
  return text
    .replace(/\/\*[\s\S]*?\*\//g, m => m.replace(/[^\n]/g, ' '))
    .split('\n')
    .map(line => line.replace(/(^|\s)\/\/.*$/, '$1'))
    .join('\n');
}

// ---------------------------------------------------------------------------
// 1. Keys used in code
// ---------------------------------------------------------------------------

const unknownKeys = [];
const T_CALL = /(?<![\w$.])t\(\s*(['"])([^'"\n]+)\1/g;
for (const file of jsFiles) {
  const text = stripComments(fs.readFileSync(file, 'utf8'));
  let m;
  while ((m = T_CALL.exec(text)) !== null) {
    const key = m[2];
    if (!(key in english)) {
      const line = text.slice(0, m.index).split('\n').length;
      unknownKeys.push({ file: path.relative(root, file), line, key });
    }
  }
}

// ---------------------------------------------------------------------------
// 3. Hardcoded user-facing text
// ---------------------------------------------------------------------------
//
// Instead of flagging every quoted string on a line, only look at positions
// where text is shown to a person:
//   * text between JSX tags            <p>Save</p>   or on its own line in JSX
//   * user-facing JSX attributes       placeholder="..." title="..." alt="..." aria-label="..."
//   * user-facing object properties    { label: '...', title: '...', description: '...' }
//   * UI feedback calls                setError('...'), alert('...'), toast('...')
// and then drop anything that is not natural-language text: URLs and API
// paths, CSS class lists, identifiers, i18n keys, constants, file names.

const UI_ATTRS = 'placeholder|title|alt|aria-label|aria-description|label|helperText|tooltip';
const UI_PROPS = 'label|title|description|message|text|heading|subtitle|placeholder|hint|tooltip|caption|cta|error';
const UI_CALLS = 'setError|setMessage|setNotice|setStatus|setSuccess|setFeedback|alert|toast|showToast|notify';

const RE_ATTR = new RegExp(`\\b(?:${UI_ATTRS})\\s*=\\s*(?:"([^"\\n]+)"|'([^'\\n]+)')`, 'g');
const RE_PROP = new RegExp(`\\b(?:${UI_PROPS})\\s*:\\s*(?:"([^"\\n]+)"|'([^'\\n]+)')`, 'g');
const RE_CALL = new RegExp(`\\b(?:${UI_CALLS})\\s*\\(\\s*(?:"([^"\\n]+)"|'([^'\\n]+)')`, 'g');
// `>text</tag>` on one line. (?<![=-]) keeps arrow functions (=>) and -> out.
const RE_INLINE_TEXT = /(?<![=\-])>([^<>{}=;()\n]*[A-Za-z][^<>{}=;()\n]*)<\//g;
// A line that is only words, directly after a tag/expression end or before a tag.
const RE_OWN_LINE_TEXT = /^[A-Za-z][A-Za-z0-9 ,.'’!?:&\/+%-]*$/;

const RE_JS_KEYWORD_LINE = /^(return|const|let|var|if|else|case|throw|break|continue|default|await|async|function|yield|export|import|try|catch|finally|for|while|switch|do|new|typeof)\b/;

function looksLikeUserText(raw) {
  const s = raw.replace(/&nbsp;|&amp;|&middot;/g, ' ').trim();
  if (s.length < 3) return false;
  if (!/[A-Za-z]{3,}/.test(s)) return false;                         // no real word
  if (/^(https?:|\/|\.{1,2}\/|#|mailto:|tel:|data:|@|\$\{)/.test(s)) return false; // URL / path / selector
  if (/:\/\//.test(s)) return false;
  if (/[\\^$|]/.test(s) && !/\s/.test(s)) return false;               // regex / escape
  const tokens = s.split(/\s+/);
  // CSS class lists and similar: every token is lowercase-with-separators.
  const cssLike = tokens.every(t => /^!?[a-z0-9]+(?:[-:/[\]%.#()][a-z0-9\-:/[\]%.#()]*)*$/.test(t))
    && tokens.some(t => /[-:/[\]%#]/.test(t));
  if (cssLike) return false;
  if (tokens.length === 1) {
    // One token is UI text only when it reads like a word: "Save", "Retry...".
    return /^[A-Z][a-z]{2,}[.!?…:]*$/.test(s);
  }
  // Several tokens: need at least one ordinary word, and not just identifiers.
  return tokens.some(t => /^[A-Za-z][a-z]{2,}[.,!?:;…]*$/.test(t));
}

function isCodeLine(line) {
  return /\b(console\.|throw\s+new\s+Error|new\s+Error\(|import\s|export\s.*from\s|logger\.|process\.env|import\.meta)/.test(line);
}

const hardcoded = [];
for (const file of jsFiles) {
  const rel = path.relative(root, file);
  const text = stripComments(fs.readFileSync(file, 'utf8'));
  const lines = text.split('\n');
  const seen = new Set();
  const add = (idx, value) => {
    const key = `${idx}:${value}`;
    if (seen.has(key)) return;
    seen.add(key);
    hardcoded.push({ file: rel, line: idx + 1, text: value.trim() });
  };

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (!line.trim() || isCodeLine(line)) continue;
    for (const re of [RE_ATTR, RE_PROP, RE_CALL]) {
      re.lastIndex = 0;
      let m;
      while ((m = re.exec(line)) !== null) {
        const value = m[1] ?? m[2];
        if (value && looksLikeUserText(value)) add(i, value);
      }
    }
    RE_INLINE_TEXT.lastIndex = 0;
    let m;
    while ((m = RE_INLINE_TEXT.exec(line)) !== null) {
      if (looksLikeUserText(m[1])) add(i, m[1]);
    }
    // Own-line JSX text: sits between a tag/expression end and the next tag.
    const trimmed = line.trim();
    if (RE_OWN_LINE_TEXT.test(trimmed) && !RE_JS_KEYWORD_LINE.test(trimmed) && looksLikeUserText(trimmed)) {
      const prev = [...lines.slice(0, i)].reverse().find(l => l.trim())?.trim() ?? '';
      const next = lines.slice(i + 1).find(l => l.trim())?.trim() ?? '';
      if (/>$/.test(prev) && !/=>$/.test(prev) || /^<\//.test(next) || /^<[A-Za-z]/.test(next)) {
        add(i, trimmed);
      }
    }
  }
}

// ---------------------------------------------------------------------------
// Report
// ---------------------------------------------------------------------------

const SAMPLE = 10;
console.log('SUPPORTED_LOCALES', localeCodes.length);

console.log('\n== 1. KEYS USED IN CODE BUT MISSING FROM en.json ==');
console.log('UNKNOWN_KEYS', unknownKeys.length);
for (const k of unknownKeys.slice(0, 30)) console.log(`${k.file}:${k.line}: ${k.key}`);

console.log('\n== 2. LOCALE DEBT (locale files vs en.json) ==');
console.log('LOCALE_ISSUES', localeIssues.length);
for (const issue of localeIssues) {
  const sample = issue.details.slice(0, SAMPLE);
  const more = issue.details.length > SAMPLE ? ` (+${issue.details.length - SAMPLE} more)` : '';
  console.log(`${issue.type.toUpperCase()} ${issue.file} count=${issue.details.length} ${JSON.stringify(sample)}${more}`);
}

console.log('\n== 3. HARDCODED UI TEXT (not routed through t()) ==');
console.log('HARDCODED_CANDIDATES', hardcoded.length);
const perFile = {};
for (const h of hardcoded) perFile[h.file] = (perFile[h.file] || 0) + 1;
for (const [f, n] of Object.entries(perFile).sort((a, b) => b[1] - a[1]).slice(0, 10)) {
  console.log(`  ${String(n).padStart(4)}  ${f}`);
}
for (const item of hardcoded.slice(0, 30)) {
  console.log(`${item.file}:${item.line}: ${item.text}`);
}

const hasIssues = unknownKeys.length > 0 || localeIssues.length > 0 || hardcoded.length > 0;
if (hasIssues) process.exit(1);
console.log('I18N_VALIDATION_PASS');
