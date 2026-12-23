'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const { buildTestCase } = require('./testcase.js');

test('normal English test case produces valid two-space indented JSON', () => {
  const input = {
    name: 'EN pork',
    ingredients: 'Water, pork, salt',
    expect: 'haram',
  };
  const json = buildTestCase(input);
  const parsed = JSON.parse(json);

  assert.deepStrictEqual(parsed, input);
  assert.strictEqual(json, JSON.stringify(input, null, 2));
});

test('JSON parsing and exact field names and order are preserved', () => {
  const json = buildTestCase({
    name: '  EN gelatin check  ',
    ingredients: 'Sugar, gelatin',
    expect: 'doubtful',
    extra: 'ignored',
  });
  const parsed = JSON.parse(json);

  assert.deepStrictEqual(Object.keys(parsed), ['name', 'ingredients', 'expect']);
  assert.strictEqual(parsed.name, 'EN gelatin check');
  assert.strictEqual(parsed.ingredients, 'Sugar, gelatin');
  assert.strictEqual(parsed.expect, 'doubtful');
});

test('quotes and apostrophes survive serialization and parsing', () => {
  const ingredients = 'Sugar, "natural flavouring", \'E471\', chef\'s "special"';
  const json = buildTestCase({
    name: 'EN quoted and apostrophe ingredients',
    ingredients,
    expect: 'doubtful',
  });
  const parsed = JSON.parse(json);

  assert.deepStrictEqual(parsed, {
    name: 'EN quoted and apostrophe ingredients',
    ingredients,
    expect: 'doubtful',
  });
});

test('newlines and backslashes survive serialization and parsing', () => {
  const ingredients = 'Water,\nRed wine vinegar \\ trace,\r\nSugar,\nSalt';
  const json = buildTestCase({
    name: 'EN multi-line and backslash ingredients',
    ingredients,
    expect: 'no_forbidden',
  });
  const parsed = JSON.parse(json);

  assert.deepStrictEqual(parsed, {
    name: 'EN multi-line and backslash ingredients',
    ingredients,
    expect: 'no_forbidden',
  });
});

test('Arabic text survives serialization and parsing unchanged', () => {
  const ingredients = 'دهن خنزير، ملح';
  const json = buildTestCase({
    name: 'AR pork fat',
    ingredients,
    expect: 'haram',
  });
  const parsed = JSON.parse(json);

  assert.ok(json.includes(ingredients));
  assert.deepStrictEqual(parsed, {
    name: 'AR pork fat',
    ingredients,
    expect: 'haram',
  });
});

test('Japanese text and multilingual Unicode with emoji survive unchanged', () => {
  const jaIngredients = '砂糖、豚肉、ゼラチン';
  const jaParsed = JSON.parse(
    buildTestCase({
      name: 'JA pork and gelatin',
      ingredients: jaIngredients,
      expect: 'haram',
    })
  );
  assert.strictEqual(jaParsed.ingredients, jaIngredients);

  const mixedIngredients =
    'Line 1: "gelatine d\'origine animale" \\ trace\n' +
    'Line 2: دهن خنزير، ملح\n' +
    'Line 3: 豚肉・ゼラチン / 猪肉 🐷 / सूअर का मांस';
  const mixedParsed = JSON.parse(
    buildTestCase({
      name: 'Mixed special characters',
      ingredients: mixedIngredients,
      expect: 'haram',
    })
  );
  assert.strictEqual(mixedParsed.ingredients, mixedIngredients);
});

test('empty ingredients with unknown verdict are accepted (matches tests/cases.json Empty list)', () => {
  const emptyJson = buildTestCase({
    name: 'Empty list',
    ingredients: '',
    expect: 'unknown',
  });
  assert.deepStrictEqual(JSON.parse(emptyJson), {
    name: 'Empty list',
    ingredients: '',
    expect: 'unknown',
  });

  const whitespaceJson = buildTestCase({
    name: 'Whitespace only list',
    ingredients: '   \n\t  ',
    expect: 'unknown',
  });
  assert.deepStrictEqual(JSON.parse(whitespaceJson), {
    name: 'Whitespace only list',
    ingredients: '   \n\t  ',
    expect: 'unknown',
  });
});

test('supports all five valid verdicts', () => {
  for (const verdict of ['haram', 'doubtful', 'no_forbidden', 'halal_certified', 'unknown']) {
    const parsed = JSON.parse(buildTestCase({ name: 'Test ' + verdict, ingredients: 'salt', expect: verdict }));
    assert.strictEqual(parsed.expect, verdict);
  }
});

test('rejects empty ingredients for non-unknown verdicts', () => {
  for (const verdict of ['haram', 'doubtful', 'no_forbidden', 'halal_certified']) {
    assert.throws(() => buildTestCase({ name: 'Empty ' + verdict, ingredients: '', expect: verdict }));
    assert.throws(() => buildTestCase({ name: 'Blank ' + verdict, ingredients: '  \n\t  ', expect: verdict }));
  }
});

test('rejects invalid verdict, empty name, non-string ingredients, and non-object inputs', () => {
  assert.throws(() => buildTestCase({ name: 'Valid name', ingredients: 'salt', expect: 'halal' }));
  assert.throws(() => buildTestCase({ name: 'Valid name', ingredients: 'salt', expect: '' }));
  assert.throws(() => buildTestCase({ name: '', ingredients: 'salt', expect: 'haram' }));
  assert.throws(() => buildTestCase({ name: '   ', ingredients: 'salt', expect: 'haram' }));
  assert.throws(() => buildTestCase({ name: 'Valid name', ingredients: null, expect: 'unknown' }));
  assert.throws(() => buildTestCase(null), TypeError);
  assert.throws(() => buildTestCase([]), TypeError);
});
