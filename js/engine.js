// openhalal engine, shared by Node (index.js) and the browser demo (web/).
// It takes the parsed rules.json and returns { check, normalize }.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.OpenHalal = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const VERDICTS = ['halal_certified', 'no_forbidden', 'doubtful', 'haram', 'unknown'];
  const GELATIN_WORD = /gelatin|j[ae]latii?n|جيلاتين|젤라틴/;

  function createChecker(RULES) {
    const ACCENTS = RULES.accents;
    const rules = RULES.rules.map((r) => ({ id: r.id, level: r.level, rx: new RegExp(r.pattern, 'gi'), explanation: r.explanation }));
    const exceptions = RULES.exceptions.map((e) => new RegExp(e.pattern, 'gi'));
    const rewrites = (RULES.rewrites || []).map((w) => ({ rx: new RegExp(w.pattern, 'gi'), keep: w.keep, replace: w.replace }));
    const MARKERS = [[/^arome_(?:alcool|viande)_(\w+)$/, '$1 flavouring'], [/^levure_biere$/, "brewer's yeast"], [/^(root|birch|ginger)_beer$/, '$1 beer'], [/^(malz|ingwer|gember)_bier$/, '$1bier']];
    const flavours = RULES.flavourings.map((f) => ({ rx: new RegExp(f.pattern, 'g'), groups: [].concat(f.group) }));
    const labels = new Set(RULES.halal_labels);

    function normalize(text) {
      let out = '';
      for (const c of String(text).replace(/İ/g, 'i').toLowerCase()) out += ACCENTS[c] ?? c;
      return out;
    }

    // Invisible characters (soft hyphen, zero-width space/joiners, word joiner, BOM) can sit inside a word
    // ("r\u200bum") or between two words ("no\ufeffpork"), and a word can be split by a hyphen at a line
    // break ("Kochschin-\nken"). Such a list is read twice, once with the word joined and once as printed,
    // and every reason found in either reading is kept.
    const INVISIBLE = /[\u00ad\u200b\u200c\u200d\u2060\ufeff]/g;
    const LINE_HYPHEN = /(?<=[a-z])-[ \t]*\r?\n[ \t]*(?=[a-z])/g;

    function search(ingredients, additives) {
      const text = normalize(ingredients);
      const joined = text.replace(INVISIBLE, '').replace(LINE_HYPHEN, '');
      if (joined === text) return tidy(scan(text, additives));
      const reasons = scan(joined, additives);
      for (const r of scan(text.replace(INVISIBLE, '|'), additives)) {
        if (!reasons.some((o) => o.level === r.level && o.found === r.found)) reasons.push(r);
      }
      return tidy(reasons);
    }

    function scan(text, additives) {
      for (const ex of exceptions) text = text.replace(ex, ' ');
      for (const w of rewrites) {
        text = text.replace(w.rx, (...m) => {
          const groups = m.slice(1, -2);
          if (w.keep) return ' ' + (groups[w.keep - 1] ?? '') + ' ';
          return w.replace.replace('{0}', groups.find(Boolean) || '');
        });
      }
      for (const f of flavours) {
        text = text.replace(f.rx, (...m) => 'arome_alcool_' + (f.groups.map((g) => m[g]).find(Boolean) || ''));
      }
      const codes = additives.map((a) => a.replace('en:', '').replace('fr:', '')).join(' ');
      const target = `${text} ${normalize(codes)}`;

      const reasons = [];
      const seen = new Set();
      for (const r of rules) {
        for (const m of target.matchAll(r.rx)) {
          let found = m[0].trim();
          for (const [mk, shown] of MARKERS) found = found.replace(mk, shown);
          const key = r.level + ':' + found;
          if (!seen.has(key)) {
            seen.add(key);
            reasons.push({ level: r.level, found, rule: r.id, explanation: r.explanation });
          }
        }
      }
      return reasons;
    }

    function tidy(reasons) {
      // "pork gelatin" found as haram: drop the plain "gelatin" doubt.
      if (reasons.some((r) => r.level === 'haram' && GELATIN_WORD.test(r.found))) {
        reasons = reasons.filter((r) => !(r.level === 'doubtful' && r.rule === 'gelatin'));
      }
      // "porc" inside "gelatine de porc": keep only the most precise mention.
      return reasons.filter((r) => !reasons.some((o) => o !== r && o.level === r.level && o.found.length > r.found.length && o.found.includes(r.found)));
    }

    function check(ingredients = '', { labels: lbl = [], additives = [], tags = [] } = {}) {
      const reasons = search(ingredients || '', additives);
      if (tags.length) {
        const t = tags.map((x) => (x.includes(':') ? x.slice(x.indexOf(':') + 1) : x).replace(/-/g, ' ')).join(', ');
        for (const r of search(t, [])) {
          if (!reasons.some((y) => y.rule === r.rule)) reasons.push(r);
        }
      }
      const certified = lbl.some((l) => labels.has(String(l).toLowerCase()));
      const empty = !(ingredients || '').trim() && !additives.length && !tags.length;
      const haram = reasons.filter((r) => r.level === 'haram');
      const doubtful = reasons.filter((r) => r.level === 'doubtful');
      if (haram.length) return { verdict: 'haram', certified, reasons: [...haram, ...doubtful] };
      if (certified) return { verdict: 'halal_certified', certified, reasons: doubtful };
      if (empty) return { verdict: 'unknown', certified, reasons: [] };
      if (doubtful.length) return { verdict: 'doubtful', certified, reasons: doubtful };
      return { verdict: 'no_forbidden', certified, reasons: [] };
    }

    return { check, normalize, VERDICTS, RULES };
  }

  return { createChecker, VERDICTS };
});
