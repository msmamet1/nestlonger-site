// Hands what a page found to the family page, inside this browser. Nothing is sent from here:
// the family page shows the list, and only what the person keeps there goes to it.
//   nlFamilyAdd.offer({ from: 'bathroom-check', name: 'the bathroom check', items: function () {
//     return { tasks: [{ title: 'Call', detail: '', href: '../grab-bars.html', pro: 'handyman' }], people: [] }; } })
// gives a button to put on the page, or null where the browser keeps nothing. A to-do can carry
// phase ('now', 'next', 'later') and due ('2027-01-04'); without a phase the first two are now.
(function () {
  var KEY = 'nl_family_add', DAY = 864e5, store = null;
  try { store = window.localStorage; store.setItem(KEY + '_ok', '1'); store.removeItem(KEY + '_ok'); } catch (e) { store = null; }
  // A page of this site, as a path. Anything else is no link.
  function path(href) {
    if (!href) return '';
    try { var u = new URL(href, location.href); return u.origin === location.origin ? u.pathname + u.hash : ''; } catch (e) { return ''; }
  }
  function list(x) { return Array.isArray(x) ? x.filter(function (i) { return i && typeof i === 'object'; }) : []; }
  function clear() { if (store) store.removeItem(KEY); }
  function save(w) { try { store.setItem(KEY, JSON.stringify(w)); return true; } catch (e) { return false; } }
  function read() {
    var w = null;
    try { w = JSON.parse(store.getItem(KEY)); } catch (e) {}
    if (!w) return null;
    w.tasks = list(w.tasks); w.people = list(w.people); w.name = String(w.name || '');
    var age = Date.now() - w.t;
    if (!(age >= 0 && age < DAY) || !w.tasks.length && !w.people.length) { clear(); return null; }
    return w;
  }
  function offer(o) {
    if (!store) return null;
    var box = document.createElement('div'), b = document.createElement('button');
    box.className = 'nl-fam-offer';
    b.type = 'button'; b.className = 'nl-btn nl-btn-ghost'; b.textContent = o.text || 'Add these to our family page';
    b.addEventListener('click', function () {
      var got = o.items(), tasks = got.tasks || [], people = got.people || [];
      if (!tasks.length && !people.length) return;
      tasks = tasks.map(function (t, i) {
        return { title: t.title, detail: t.detail || '', href: path(t.href), pro: t.pro || '', phase: t.phase || (i < 2 ? 'now' : 'next'), due: t.due || '' };
      });
      if (!save({ t: Date.now(), from: o.from, name: o.name, tasks: tasks, people: people })) return;
      if (window.gtag) gtag('event', 'family_add', { from: o.from, count: tasks.length + people.length, transport_type: 'beacon' });
      location.href = '/family/';
    });
    box.appendChild(b);
    if (o.note !== false) {
      var p = document.createElement('p');
      p.className = 'nl-start-note';
      p.textContent = 'A private page your family shares. You pick which ones to keep.';
      box.appendChild(p);
    }
    return box;
  }
  window.nlFamilyAdd = { offer: offer, read: read, save: save, clear: clear };
})();
