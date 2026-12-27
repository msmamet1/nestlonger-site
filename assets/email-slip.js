// A slip in a well-known email name, offered back corrected: ana@gmial.com, ana@gmail.com.
//   var slip = nlEmailSlip(input);        // watches one email box and asks under it
//   if (slip.ask()) return;               // in the button's handler: true when it has only just asked
// Used by the free plan and the family page. It is a list in the page: nothing is sent to check.
window.nlEmailSlip = function (input) {
  var OFFER = ['gmail.com', 'yahoo.com', 'hotmail.com', 'outlook.com', 'icloud.com', 'comcast.net', 'verizon.net'];
  // Real names one letter from others: right as typed, and never offered for another name.
  var SHORT = ['aol.com', 'msn.com', 'live.com', 'me.com'];
  var FINE = ['ymail.com', 'email.com', 'mail.com', 'gmx.com', 'rocketmail.com', 'att.net'];
  var asked = {}, shownAt = 0, waiting = 0, box = null;

  // One letter missing, added, changed, or two side by side swapped.
  function oneSlip(a, b) {
    var i = 0, x = a.length, y = b.length;
    while (i < x && i < y && a[i] === b[i]) i++;
    while (x > i && y > i && a[x - 1] === b[y - 1]) { x--; y--; }
    var left = a.slice(i, x), right = b.slice(i, y);
    return left.length < 2 && right.length < 2 || left.length === 2 && left === right[1] + right[0];
  }
  function better(email) {
    var m = /^([^\s@]+)@([^\s@]+)$/.exec(email.trim());
    if (!m) return '';
    var end = m[2].toLowerCase(), all = OFFER.concat(SHORT);
    if (all.concat(FINE).indexOf(end) > -1) return '';
    var name = /^(.+)\.(?:con|cmo|comm)$/.exec(end);
    var hit = name && all.filter(function (d) { return d.split('.')[0] === name[1]; })[0] ||
      OFFER.filter(function (d) { return oneSlip(end, d); })[0];
    return hit ? m[1] + '@' + hit : '';
  }
  function clear() { clearTimeout(waiting); waiting = 0; if (box) box.textContent = ''; }
  function place() {
    if (box && box.isConnected) return;
    box = document.createElement('p');
    box.className = 'nl-field-help nl-email-slip';
    box.setAttribute('role', 'status');
    input.after(box);
  }
  function show() {
    waiting = 0;
    var typed = input.value.trim(), right = better(typed);
    if (!right || asked[typed] || !input.isConnected) return false;
    asked[typed] = true; shownAt = Date.now();
    place();
    var yes = document.createElement('button');
    yes.type = 'button'; yes.className = 'nl-link-btn'; yes.textContent = 'Yes, use that';
    yes.addEventListener('click', function () {
      input.value = right;
      input.dispatchEvent(new Event('input', { bubbles: true }));
      input.focus();
    });
    box.append('Did you mean ' + right + '? ', yes);
    return true;
  }
  input.addEventListener('focus', place);
  input.addEventListener('input', clear);
  // A press on the button leaves the box first. Asking a moment later keeps the button where the finger is.
  input.addEventListener('blur', function () { clearTimeout(waiting); waiting = setTimeout(show, 250); });
  return { ask: function () { clearTimeout(waiting); return show() || !!(box && box.textContent) && Date.now() - shownAt < 700; } };
};
