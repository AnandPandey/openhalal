// One worker per pattern, launched by audit_patterns.py with a hard timeout.
'use strict';
const { readFileSync } = require('node:fs');
const { performance } = require('node:perf_hooks');

const [pattern, texts] = JSON.parse(readFileSync(0, 'utf8'));
// The flags of js/engine.js: the text is lower-cased before matching, so no "i".
const rx = new RegExp(pattern, 'g');

function scan(text) {
  const start = performance.now();
  for (const _ of text.matchAll(rx)) { /* consume every match */ }
  return performance.now() - start;
}

const medians = texts.map((text) => [scan(text), scan(text), scan(text)].sort((a, b) => a - b)[1]);
console.log(JSON.stringify(medians));
