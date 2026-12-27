// Keeps what is typed, chosen or ticked on a page while its tab is open, so a page that
// reloads by itself (a phone short of memory does that) comes back with the words still there.
// Kept in sessionStorage under the page's own path: the browser clears it when the tab closes,
// and nothing is sent. Add it to a page with boxes to fill in, after the page's own script, and
// say there "What you type stays in this tab until you close it." Not kept: a box in a form that
// is sent to us, a quick check's answers, the search box, and anything marked data-nokeep.
(function () {
  var main = document.querySelector('main'), KEY = 'nl-keep:' + location.pathname, store;
  try { store = window.sessionStorage; store.getItem(KEY); } catch (e) { return; } // storage refused: as before
  if (!main || !store) return;

  var OFF = '[data-nokeep], form[action*="/api/"], form[action*="start/"], [role="search"]';
  function ticks(el) { return el.type === 'checkbox' || el.type === 'radio'; }
  // Every box by a name that is the same after a reload: its id, or its name and place among
  // the boxes of that name. The page may add boxes as it goes, so this is read each time.
  function boxes() {
    var seen = {}, all = {};
    [].forEach.call(main.querySelectorAll('input, select, textarea'), function (el) {
      if (/^(hidden|submit|button|reset|password|file|search|image)$/.test(el.type) || el.closest(OFF)) return;
      if (el.type === 'radio' && el.closest('.nl-quickcheck')) return;
      var name = el.id ? '#' + el.id : (el.name || el.type) + (ticks(el) ? '=' + el.value : '');
      seen[name] = (seen[name] || 0) + 1;
      all[name + (seen[name] > 1 ? '~' + seen[name] : '')] = el;
    });
    return all;
  }
  function now(el) { return ticks(el) ? el.checked : el.value; }
  function blank(el) {
    if (ticks(el)) return el.defaultChecked;
    if (el.tagName !== 'SELECT') return el.defaultValue;
    var pick = [].filter.call(el.options, function (o) { return o.defaultSelected; })[0] || el.options[0];
    return pick ? pick.value : '';
  }
  // The signals a person's typing makes, so the page's totals and results follow.
  function tell(el) {
    ['input', 'change'].forEach(function (type) { el.dispatchEvent(new Event(type, { bubbles: true })); });
  }
  function put(el, value) {
    if (ticks(el)) el.checked = !!value; else el.value = value;
    tell(el);
  }

  var kept = {}, busy = false, wait;
  try { kept = JSON.parse(store.getItem(KEY)) || {}; } catch (e) { kept = {}; }

  function save() {
    clearTimeout(wait);
    var all = boxes(), out = {}, any = false;
    Object.keys(kept).forEach(function (k) {
      var value = all[k] ? now(all[k]) : kept[k];
      if (all[k] && value === blank(all[k])) return;
      out[k] = value; any = true;
    });
    try { if (any) store.setItem(KEY, JSON.stringify(out)); else store.removeItem(KEY); } catch (e) { /* full: as before */ }
  }
  function changed(ev) {
    if (busy) return;
    var all = boxes();
    Object.keys(all).forEach(function (k) {
      // The other choices of the same question go with it.
      if (all[k] === ev.target || (ev.target.type === 'radio' && all[k].type === 'radio' && all[k].name === ev.target.name)) kept[k] = 1;
    });
    clearTimeout(wait);
    wait = setTimeout(save, 250);
  }
  main.addEventListener('input', changed);
  main.addEventListener('change', changed);
  main.addEventListener('click', function (ev) { // a page's own "start again" button empties boxes
    if (!busy && ev.target.closest('button')) { clearTimeout(wait); wait = setTimeout(save, 250); }
  });
  window.addEventListener('pagehide', save);

  // Put back. A box that only appears once another is filled gets its turn on a later round.
  function restore() {
    var left = Object.keys(kept), first = null, round = 0;
    busy = true;
    while (left.length && round++ < 5) {
      var all = boxes(), before = left.length;
      left = left.filter(function (k) {
        var el = all[k];
        if (!el) return true;
        if (now(el) !== kept[k]) put(el, kept[k]);
        if (!first && now(el) === kept[k]) first = el;
        return false;
      });
      if (left.length === before) break;
    }
    busy = false;
    return first;
  }
  function line() {
    var all = boxes(), top = all[Object.keys(all)[0]], p = document.createElement('p'), b = document.createElement('button');
    if (!top) return;
    p.className = 'nl-kept';
    p.appendChild(document.createTextNode('Your words from earlier are still here. '));
    b.type = 'button'; b.className = 'nl-link-btn'; b.textContent = 'Clear them';
    p.appendChild(b);
    b.addEventListener('click', function () {
      var all = boxes();
      busy = true;
      Object.keys(kept).forEach(function (k) { if (all[k]) put(all[k], blank(all[k])); });
      busy = false; kept = {};
      save();
      p.remove();
      if (document.contains(top)) top.focus({ preventScroll: true });
    });
    // Above the first box, and above the row, table or group of questions it is in.
    var at = top.closest('table, fieldset, form, ul, ol') || top.closest('label') || top;
    while (at.parentNode !== main && /^(flex|grid|inline-flex|inline-grid)$/.test(getComputedStyle(at.parentNode).display)) at = at.parentNode;
    var label = at.previousElementSibling;
    if (label && label.tagName === 'LABEL') at = label;
    at.parentNode.insertBefore(p, at);
  }
  if (restore()) line();
})();
