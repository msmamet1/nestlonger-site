// "Send this page" and "Print it", above "Read next". On a phone the button opens the phone's own
// share menu; where a browser has none it offers an email and a copied link. The address is always
// the page's canonical one plus ?from=share, so nothing typed or searched on the page goes with it.
// The line is made here, so it isn't there with JavaScript off. The page counts the press and
// nothing else: not who it went to, not how. tools/sync-shared-links.py loads it on the pages with "Read next".
(function () {
  var next = document.querySelector('.nl-read-next'), canon = document.querySelector('link[rel=canonical]');
  var h1 = document.querySelector('main h1');
  if (!next || !canon || !h1) return;
  var address = canon.href.split(/[?#]/)[0] + '?from=share';
  var title = h1.textContent.replace(/\s+/g, ' ').trim();

  function add(tag, name, text, to) {
    var el = document.createElement(tag);
    if (name) el.className = name;
    if (text) el.textContent = text;
    if (tag === 'button') el.type = 'button';
    if (to) to.appendChild(el);
    return el;
  }

  // The last part of the page may have a print button of its own; one there is enough.
  function printsAlready() {
    var heads = [].filter.call(document.querySelectorAll('main h2'), function (h) {
      return !h.closest('.nl-read-next, .nl-post-sources, .nl-post-faq, .nl-sheet, [hidden]');
    });
    var last = heads[heads.length - 1];
    return [].some.call(document.querySelectorAll('main button'), function (b) {
      return /^Print\b/.test(b.textContent.trim()) && !b.closest('.nl-send') &&
        (!last || last.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
    });
  }

  var box = add('div', 'nl-send'), ways, said;
  add('p', 'nl-send-h', 'Does someone else in the family need this?', box);
  var row = add('div', 'nl-send-row', '', box);
  var send = add('button', 'nl-btn nl-btn-ghost', 'Send this page', row);
  if (!printsAlready()) {
    add('button', 'nl-btn nl-btn-ghost', 'Print it', row).addEventListener('click', function () { window.print(); });
  }

  function copied(ok) {
    said.textContent = ok ? 'Link copied' : 'Copy this address: ' + address;
  }
  function copyOld() {
    var t = add('textarea', '', '', box), ok = false;
    t.value = address; t.setAttribute('readonly', ''); t.select();
    try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
    t.remove();
    return ok;
  }
  function offer() {
    if (ways) { ways.hidden = !ways.hidden; send.setAttribute('aria-expanded', String(!ways.hidden)); return; }
    ways = add('div', 'nl-send-row nl-send-ways', '', box);
    var mail = add('a', 'nl-link-btn', 'Email it', ways);
    mail.href = 'mailto:?subject=' + encodeURIComponent(title) + '&body=' + encodeURIComponent(title + '\n' + address);
    var copy = add('button', 'nl-link-btn', 'Copy the link', ways);
    said = add('span', 'nl-send-said', '', ways);
    said.setAttribute('role', 'status');
    copy.addEventListener('click', function () {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(address).then(function () { copied(true); }, function () { copied(copyOld()); copy.focus(); });
      } else { copied(copyOld()); copy.focus(); }
    });
    send.setAttribute('aria-expanded', 'true');
  }

  send.addEventListener('click', function () {
    if (window.gtag) gtag('event', 'page_send');
    if (!navigator.share) { offer(); return; }
    navigator.share({ title: title, url: address }).catch(function (e) {
      if (e && e.name !== 'AbortError') offer();
    });
  });
  next.parentNode.insertBefore(box, next);
})();
