(function () {
  'use strict';

  const VALID_VERDICTS = new Set([
    'haram',
    'doubtful',
    'no_forbidden',
    'halal_certified',
    'unknown',
  ]);

  /**
   * Build a formatted JSON test case compatible with tests/cases.json.
   *
   * @param {{ name: string, ingredients: string, expect: string }} input
   * @returns {string} Pretty-printed JSON string with keys in order: name, ingredients, expect.
   */
  function buildTestCase(input) {
    if (!input || typeof input !== 'object' || Array.isArray(input)) {
      throw new TypeError('Test case input must be an object.');
    }

    const { name, ingredients, expect } = input;

    if (typeof name !== 'string' || !name.trim()) {
      throw new Error('Test case name must be a non-empty string.');
    }
    if (typeof ingredients !== 'string') {
      throw new Error('Test case ingredients must be a string.');
    }
    if (typeof expect !== 'string' || !VALID_VERDICTS.has(expect)) {
      throw new Error('Expected verdict must be one of: haram, doubtful, no_forbidden, halal_certified, unknown.');
    }
    if (expect !== 'unknown' && !ingredients.trim()) {
      throw new Error('Test case ingredients must be a non-empty string unless expected verdict is unknown.');
    }

    return JSON.stringify(
      {
        name: name.trim(),
        ingredients,
        expect,
      },
      null,
      2
    );
  }

  globalThis.buildTestCase = buildTestCase;
  if (typeof module !== 'undefined') module.exports = { buildTestCase };
})();
