// Hands what a page found to the family page, inside this browser. Nothing is sent from here:
// the family page shows the list, and only what the person keeps there goes to it.
//   nlFamilyAdd.offer({ from: 'bathroom-check', name: 'the bathroom check', items: function () {
//     return { tasks: [{ title: 'Call', detail: '', href: '../grab-bars.html', pro: 'handyman' }], people: [] }; } })
// gives a button to put on the page, or null where the browser keeps nothing. A to-do can carry
// phase ('now', 'next', 'later') and due ('2027-01-04'); without a phase the first two are now. One with
// a day can come back: repeat is 'month', '3months' or 'year', and anything else is dropped.
// note is the line under the button, or false for none.
// Two kinds of page need no script of their own: the to-do tools/build-family-todos.py writes
// (data-family-todo) and the phone numbers on the town pages (data-family-town, data-family-list).
(function () {
  var KEY = 'nl_family_add', DAY = 864e5, OFTEN = ['month', '3months', 'year'], store = null;
  try { store = window.localStorage; store.setItem(KEY + '_ok', '1'); store.removeItem(KEY + '_ok'); } catch (e) { store = null; }
  // A page of this site, as a path. Anything else is no link.
  function path(href) {
    if (!href) return '';
    try { var u = new URL(href, location.href); return u.origin === location.origin ? u.pathname + u.hash : ''; } catch (e) { return ''; }
  }
  function list(x) { return Array.isArray(x) ? x.filter(function (i) { return i && typeof i === 'object'; }) : []; }
  function clear() { if (store) store.removeItem(KEY); }
  function save(w) { try { store.setItem(KEY, JSON.stringify(w)); return true; } catch (e) { return false; } }
  function fit(t) { if (OFTEN.indexOf(t.repeat) < 0 || !t.due) delete t.repeat; return t; }
  function read() {
    var w = null;
    try { w = JSON.parse(store.getItem(KEY)); } catch (e) {}
    if (!w) return null;
    w.tasks = list(w.tasks); w.tasks.forEach(fit); w.people = list(w.people); w.name = String(w.name || '');
    var age = Date.now() - w.t;
    if (!(age >= 0 && age < DAY) || !w.tasks.length && !w.people.length) { clear(); return null; }
    return w;
  }
  function hand(o) {
    var got = o.items(), tasks = got.tasks || [], people = got.people || [];
    if (!tasks.length && !people.length) return;
    tasks = tasks.map(function (t, i) {
      return fit({ title: t.title, detail: t.detail || '', href: path(t.href), pro: t.pro || '', phase: t.phase || (i < 2 ? 'now' : 'next'), due: t.due || '', repeat: t.repeat });
    });
    if (!save({ t: Date.now(), from: o.from, name: o.name, tasks: tasks, people: people })) return;
    if (window.gtag) gtag('event', 'family_add', { from: o.from, count: tasks.length + people.length, transport_type: 'beacon' });
    location.href = '/family/';
  }
  function offer(o) {
    if (!store) return null;
    var box = document.createElement('div'), b = document.createElement('button');
    box.className = 'nl-fam-offer';
    b.type = 'button'; b.className = 'nl-btn nl-btn-ghost'; b.textContent = o.text || 'Add these to our family page';
    b.addEventListener('click', function () { hand(o); });
    box.appendChild(b);
    if (o.note !== false) {
      var p = document.createElement('p');
      p.className = 'nl-start-note';
      p.textContent = o.note || 'A private page your family shares. You pick which ones to keep.';
      box.appendChild(p);
    }
    return box;
  }
  // One to-do at the end of a guide or a main page. No link where the browser keeps nothing.
  function todo(box) {
    var d = box.dataset, b = document.createElement('button');
    b.type = 'button'; b.className = 'nl-link-btn'; b.textContent = 'Save this for later on our family page';
    b.addEventListener('click', function () {
      hand({ from: d.from, name: d.name, items: function () { return { tasks: [{ title: d.familyTodo, href: d.href || location.pathname, phase: d.phase, pro: d.pro }] }; } });
    });
    box.appendChild(b);
  }
  // A town page's numbers: one button for the two offices to call first, one for each agency in a list.
  function town(box) {
    var name = box.dataset.familyTown, place = 'the ' + name + ' page', from = 'From NestLonger’s ' + name + ' page.';
    function person(link, who, what, role) { return { name: who, role: role || 'other', phone: link.textContent, about: what + '. ' + from }; }
    function button(text, label, people) {
      var b = document.createElement('button');
      b.type = 'button'; b.className = 'nl-link-btn nl-fam-save'; b.textContent = text;
      if (label) b.setAttribute('aria-label', label);
      b.addEventListener('click', function () { hand({ from: 'who-helps', name: place, items: function () { return { people: people }; } }); });
      return b;
    }
    var first = [].map.call(box.querySelectorAll('[data-family-name]'), function (a) { return person(a, a.dataset.familyName, a.dataset.familyAbout); });
    if (first.length) box.appendChild(button('Save both numbers to our family page', '', first));
    [].forEach.call(document.querySelectorAll('[data-family-list] a[href^="tel:"]'), function (a) {
      var list = a.closest('[data-family-list]').dataset, who = a.closest('tr').querySelector('strong').textContent;
      a.insertAdjacentElement('afterend', button('Save', 'Save ' + who, [person(a, who, list.familyList, list.familyRole)]));
    });
  }
  function wire() {
    if (!store) return;
    [].forEach.call(document.querySelectorAll('[data-family-todo]'), todo);
    [].forEach.call(document.querySelectorAll('[data-family-town]'), town);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', wire); else wire();
  window.nlFamilyAdd = { offer: offer, read: read, save: save, clear: clear };
})();
