'use strict';
const test = require('node:test');
const assert = require('node:assert');
const { check } = require('./index.js');
const cases = require('../tests/cases.json');

for (const c of cases) {
  test(c.name, () => {
    const r = check(c.ingredients || '', { labels: c.labels || [], additives: c.additives || [], tags: c.tags || [] });
    assert.strictEqual(r.verdict, c.expect, JSON.stringify(r));
    if ('reasons' in c) assert.strictEqual(r.reasons.length, c.reasons, JSON.stringify(r));
    if ('found' in c) assert.deepStrictEqual(r.reasons.map((x) => x.found).sort(), [...c.found].sort(), JSON.stringify(r));
    if ('rules' in c) assert.deepStrictEqual(r.reasons.map((x) => x.rule).sort(), [...c.rules].sort(), JSON.stringify(r));
  });
}
