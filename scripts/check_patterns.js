// Worker for validate_rules.py: compiles every pattern the way JavaScript sees it and lists its matches.
// Input on stdin: [patterns, corpus]. Output: one entry per pattern, either
// {"error": "..."} or {"matches": {"<corpus index>": [match, ...]}} with only the texts that match.
'use strict';
const { readFileSync } = require('node:fs');

const [patterns, corpus] = JSON.parse(readFileSync(0, 'utf8'));

const out = patterns.map((pattern) => {
  try {
    // The "u" flag is the strict syntax: it rejects Python-only syntax that plain JavaScript would
    // read as literal text (\Z, \A, {,n}) instead of failing.
    new RegExp(pattern, 'u');
  } catch (error) {
    return { error: `JavaScript (u flag): ${error.message}` };
  }
  let rx;
  try {
    // The flags of js/engine.js.
    rx = new RegExp(pattern, 'g');
  } catch (error) {
    return { error: `JavaScript: ${error.message}` };
  }
  const matches = {};
  corpus.forEach((text, index) => {
    const found = Array.from(text.matchAll(rx), (m) => m[0]);
    if (found.length) matches[index] = found;
  });
  return { matches };
});
process.stdout.write(JSON.stringify(out));
