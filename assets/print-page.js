// Makes a page ready for paper when someone uses the browser's own Print: closed questions print
// with their answers, empty boxes and calculators stay out, and the last line says which page it is
// and the day it was printed. It only adds marks and lines that show on paper; the rules are under
// PRINTED PAGES in styles.css. A page's own print buttons (a sheet, a checklist) are left alone.
// tools/sync-shared-links.py puts it on every page it is for. Sends nothing.
(function () {
  var body = document.body, main = document.querySelector('main');
  if (!main) return;
  var FEW = 12; // with more questions than this, the ones left closed print as a list of titles
  var OWN = /(^|\s)nl-\S+-(print|paper)(\s|$)/;
  var TYPED = 'input:not([type=checkbox]):not([type=radio]):not([type=hidden]):not([type=submit]):not([type=button]), select, textarea';
  var CSS_OPENS = window.CSS && CSS.supports && CSS.supports('selector(::details-content)');
  var opened = [];

  function all(sel, root) { return [].slice.call((root || main).querySelectorAll(sel)); }
  function add(tag, name, text) {
    var el = document.createElement(tag);
    el.className = name; el.textContent = text;
    return el;
  }
  function changed(el) {
    if (el.type === 'checkbox' || el.type === 'radio') return el.checked !== el.defaultChecked;
    if (el.tagName !== 'SELECT') return el.value !== el.defaultValue && el.value.trim() !== '';
    var first = [].filter.call(el.options, function (o) { return o.defaultSelected; })[0] || el.options[0];
    return !!first && el.value !== first.value;
  }

  function clear() {
    body.classList.remove('nl-page-print');
    all('.nl-print-off').forEach(function (el) { el.classList.remove('nl-print-off'); });
    all('.nl-print-shut').forEach(function (el) { el.classList.remove('nl-print-shut'); });
    all('.nl-print-line').forEach(function (el) { el.remove(); });
    shut();
  }
  function shut() { opened.forEach(function (d) { d.open = false; }); opened = []; }

  function questions() {
    var items = all('.nl-faq-item'), rest = [];
    if (items.length > FEW) rest = items.filter(function (d) { return !d.open; });
    rest.forEach(function (d) { d.classList.add('nl-print-off'); });
    all('.nl-faq-group').forEach(function (g) {
      if (!g.querySelector('.nl-faq-item:not(.nl-print-off)')) g.classList.add('nl-print-off');
    });
    if (!rest.length) return null;
    var box = add('div', 'nl-print-line nl-print-more', ''), list = document.createElement('ul');
    box.appendChild(add('h2', '', 'More answers on this page'));
    rest.forEach(function (d) { list.appendChild(add('li', '', d.querySelector('summary').textContent.replace(/\s+/g, ' ').trim())); });
    box.appendChild(list);
    return box;
  }

  // A long list of agencies or towns that is still closed prints as one line that says where it is.
  function lists() {
    all('.nl-steps-fold').forEach(function (d) {
      var says = d.querySelector('.nl-steps-fold-show');
      if (d.open || !says || !/(agencies|hospices|homes|towns)$/.test(says.textContent.trim())) return;
      d.classList.add('nl-print-shut');
      if (d.parentElement.closest('.nl-print-shut')) return;
      var what = says.textContent.trim().replace(/^Show (.)/, function (m, c) { return c.toUpperCase(); });
      d.parentNode.insertBefore(add('p', 'nl-print-line', what + ' are listed on the page.'), d);
    });
  }

  function boxes() {
    var cards = [];
    all(TYPED).forEach(function (el) {
      var card = el, up = el.parentElement;
      for (; up && up !== main; up = up.parentElement) if (up.matches('form, .nl-form-card, .nl-quickcheck')) card = up;
      if (card === el) card = el.closest('.nl-field') || el.closest('label') || el;
      if (cards.indexOf(card) < 0) cards.push(card);
    });
    cards.forEach(function (card) {
      var inside = card.matches(TYPED) ? [card] : all('input, select, textarea', card);
      var sheet = card.closest('.nl-sheet') || card.querySelector('.nl-sheet, .nl-sheet-line, .nl-sheet-table');
      if (!inside.some(changed) && !sheet) { card.classList.add('nl-print-off'); return; }
      // Something was typed: that prints with the result, and the boxes left empty don't.
      all('.nl-field', card).forEach(function (f) {
        if (!all('input, select, textarea', f).some(function (el) { return el.type === 'checkbox' || el.type === 'radio' ? el.checked : el.value.trim(); })) f.classList.add('nl-print-off');
      });
    });
  }

  function shown(el) { return !el.classList.contains('nl-print-off') && el.getClientRects().length > 0; }
  // A heading whose whole part stays off the paper goes with it.
  function headings() {
    all('h2, h3').forEach(function (h) {
      var next = h.nextElementSibling, gone = false;
      while (next && !shown(next)) { gone = gone || next.classList.contains('nl-print-off'); next = next.nextElementSibling; }
      if (gone && (!next || (/^H[1-6]$/.test(next.tagName) && next.tagName <= h.tagName))) h.classList.add('nl-print-off');
    });
    all('.nl-post-faq, section').forEach(function (s) {
      if (s.querySelector('.nl-print-off') && !all(':scope > *', s).some(shown)) s.classList.add('nl-print-off');
    });
  }

  function open() {
    clear();
    if (OWN.test(body.className)) return;
    body.classList.add('nl-page-print');
    var more = questions();
    lists();
    boxes();
    headings();
    if (!CSS_OPENS) all('details').forEach(function (d) {
      if (!d.open && !d.matches('.nl-print-off, .nl-print-shut')) { d.open = true; opened.push(d); }
    });
    if (more) main.appendChild(more);
    var link = document.querySelector('link[rel=canonical]');
    var path = link ? link.href.replace(/^https?:\/\/[^/]+/, '') : location.pathname;
    main.appendChild(add('p', 'nl-print-line nl-print-from', 'From www.nestlonger.com' + path + '. Printed ' +
      new Date().toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' }) +
      '. Rules, prices and phone numbers change: check the page for the current ones.'));
  }
  window.addEventListener('beforeprint', open);
  // The marks stay until the next print, because a phone can say it is done before it has drawn
  // the pages. They show on paper only, so the screen is as it was.
  window.addEventListener('afterprint', shut);
})();
