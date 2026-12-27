// Lets a box that takes inches be filled in the way a tape measure shows it: 31, 31.5, 31,5,
// 31 1/2, 31-1/2, or 31 with 1/2 picked in the second box this adds beside it. A number box would
// drop the slash and the space without a word and answer for the wrong number.
//
// Mark the box data-inches="31 or 31.5" (a number that fits it, for the message) and keep its min
// and max; data-feet does the same without the second box. Load this just before the page's own
// script, which asks for the numbers when its button is pressed:
//   nlInches.check([boxes])   false when one can't be read: the reason is shown under it
//   nlInches.value(box)       the number, or null when both parts are empty
//   nlInches.tape(n, unit)    n as a tape says it: "31 1/2", or "31 1/2 inches" with unit true
//   nlInches.pair(box)        sets up a box the page adds later; nlInches.copy(from, to) copies both parts
// With JavaScript off the box stays the plain number box it is in the page. Nothing is sent.
window.nlInches = (function () {
  var EIGHTHS = ['', '1/8', '1/4', '3/8', '1/2', '5/8', '3/4', '7/8'];
  var SIGNS = { '¼': '1/4', '½': '1/2', '¾': '3/4', '⅛': '1/8', '⅜': '3/8', '⅝': '5/8', '⅞': '7/8' };

  function make(tag, attrs, text) {
    var n = document.createElement(tag);
    for (var k in attrs) n.setAttribute(k, attrs[k]);
    if (text) n.textContent = text;
    return n;
  }
  function tape(n, unit) {
    var whole = Math.floor(n), part = (n - whole) * 8, text = String(n);
    if (part && part % 1 === 0) text = (whole ? whole + ' ' : '') + EIGHTHS[part];
    return unit ? text + (n > 0 && n <= 1 ? ' inch' : ' inches') : text;
  }

  // What is typed, as {n: number, part: true when it has a fraction or a decimal}, or null.
  function parse(raw) {
    var t = raw.replace(/[¼½¾⅛⅜⅝⅞]/g, function (c) { return ' ' + SIGNS[c]; }).replace(/⁄/g, '/').trim()
      .replace(/\s*(?:["”″]|''|inches|inch|in\.?)$/i, '').trim(), m;
    if (/^\d+$/.test(t)) return { n: +t, part: false };
    if (/^\d*[.,]\d+$/.test(t)) return { n: parseFloat(t.replace(',', '.')), part: true };
    m = t.match(/^(?:(\d+)(?:\s+|\s*-\s*))?(\d+)\s*\/\s*(2|4|8|16|32|64)$/);
    return m && +m[2] > 0 && +m[2] < +m[3] ? { n: +(m[1] || 0) + m[2] / m[3], part: true } : null;
  }

  function read(box) {
    var raw = box.value.trim(), pick = box.nlPick ? box.nlPick.value : '', got = raw === '' ? null : parse(raw), n;
    var feet = box.hasAttribute('data-feet');
    if (raw !== '' && !got) return { why: 'Type ' + (feet ? 'feet' : 'inches') + ', such as ' + (box.getAttribute('data-inches') || box.getAttribute('data-feet')) + '.' };
    if (got && got.part && pick) return { why: 'Use one: 31.5, or 31 and 1/2.' };
    if (!got && !pick) return { n: null };
    n = (got ? got.n : 0) + (pick ? +pick / 8 : 0);
    if (n < box.nlMin || n > box.nlMax) return { why: 'That is outside ' + tape(box.nlMin) + ' to ' + tape(box.nlMax) + (feet ? ' feet' : ' inches') + '. Check the tape.' };
    return { n: n };
  }
  function say(box, why) {
    box.nlWhy.textContent = why || '';
    if (why) box.setAttribute('aria-invalid', 'true'); else box.removeAttribute('aria-invalid');
  }
  function check(boxes) {
    var first = null;
    boxes.forEach(function (box) {
      var why = read(box).why;
      say(box, why);
      if (why && !first) first = box;
    });
    if (first) first.focus();
    return !first;
  }

  function pair(box) {
    var label = box.id && document.querySelector('label[for="' + box.id + '"]');
    var row = make('div', { 'class': 'nl-inches' }), and, pick;
    box.nlMin = +box.getAttribute('min'); box.nlMax = +box.getAttribute('max');
    ['min', 'max', 'step'].forEach(function (a) { box.removeAttribute(a); });
    box.type = 'text';
    box.setAttribute('inputmode', 'decimal');
    box.setAttribute('autocomplete', 'off');
    // Two boxes on a phone leave no room for "For example, ".
    if (box.placeholder) box.placeholder = box.placeholder.replace(/^For example, /, '');
    box.nlWhy = make('p', { 'class': 'nl-start-err', role: 'alert', id: box.id + '-why' });
    box.setAttribute('aria-describedby', ((box.getAttribute('aria-describedby') || '') + ' ' + box.id + '-why').trim());
    if (box.parentNode) box.parentNode.insertBefore(row, box);
    row.appendChild(box);
    if (!box.hasAttribute('data-feet')) {
      and = make('span', { 'class': 'nl-inches-and' }, 'and');
      pick = box.nlPick = make('select', { 'class': 'nl-select', id: box.id + '-and',
        'aria-label': 'Fraction of an inch' + (label ? ', ' + label.textContent.trim() : '') });
      EIGHTHS.forEach(function (f, i) { pick.appendChild(make('option', { value: i || '' }, f || 'no fraction')); });
      row.appendChild(and); and.appendChild(pick);
      pick.addEventListener('change', function () { say(box); });
    }
    row.appendChild(box.nlWhy);
    box.addEventListener('input', function () { say(box); });
    return row;
  }
  function copy(from, to) {
    to.value = from.value;
    if (from.nlPick && to.nlPick) to.nlPick.value = from.nlPick.value;
  }

  [].forEach.call(document.querySelectorAll('input[data-inches], input[data-feet]'), pair);
  return { check: check, value: function (box) { var n = read(box).n; return n === undefined ? null : n; }, tape: tape, pair: pair, copy: copy };
})();
