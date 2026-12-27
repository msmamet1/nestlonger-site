// Fills in an agency's own PDF form in the reader's browser: what they type is written onto the
// agency's pages here, and nothing typed is sent anywhere. The page holds the boxes; a small file
// in assets/forms/ says where each box's words go, and the agency's PDF sits beside it, unchanged.
//
//   <div class="nl-fill" data-fill="assets/forms/<form>.json" hidden>
//     boxes named with data-word="parent", one <button data-fill-make>, an empty
//     <p class="nl-start-err" role="alert">, and <div data-fill-ready hidden> with
//     <a data-fill-open>, <button data-fill-share> and <a data-fill-save>
//   A <button data-fill-more="id"> opens the part of the box with that id.
//
// A place in that small file is a spot on the page (x, y and width) or, where the agency's PDF has
// its own boxes, a "field": the box's full name. Some agencies' files hold a second, hidden copy
// of the form (XFA) that Acrobat would show in place of ours, so it is taken out. When a box isn't
// in this <div>, the one of that name elsewhere on the page is used, so two forms can share a name.
//
// "when" uses a place only for some answers: {"box": "sign", "is": ["yes"]}. On the page, a line
// with data-fill-when="sign=yes" (or "sign=no,power") shows only for those answers; "&" joins two.
//
// "as" turns what was typed into the form's own way: a date like 3/14/1942 (date, digits, month,
// day, year), a month and year (month-year), a name (initials), a phone (phone for its ten digits,
// or phone-area, phone-start, phone-end), an address on one line (street, city, state, zip).
// "house" and "road" are the two halves of the street, "money" a sum in dollars, "sum" several added
// up, "tax-year" a town's tax year and "july" the July that begins it.
// "tick" ticks a box when its words are there. "at" lines several boxes' words up under the labels
// of one long line. "since" is the first year a date may have, and "old" what to say before it. "front" is a second PDF, such as a fax cover sheet, with its own "words"; its
// pages go first in the same file.
//
// "pages" keeps only those pages of a file that has no boxes of its own, such as [1].
//
// "todo" is what is left to do once the file is made: a title, a line of detail, "when", and "due", the
// id of the element whose data-due holds a day. A button in the ready part hands them to the family
// page (assets/family-add.js, loaded on the page too). They are our words, the same for everyone.
//
// data-fill-people="agent,agent-phone;second,second-phone" names the boxes for a helper's name and
// phone (two boxes for one name: "helper-first+helper-last"). When the family page opened this page,
// in this tab, the names it left there are offered above them. Nothing else puts names there.
//
// data-fill="assets/forms/{which}.json" takes the form's name from the box called "which", for a
// question that picks between two forms.
//
// data-fill-all="assets/all-forms.json" makes several forms from one set of boxes, in one file with a
// first page that lists what is left. That file names the forms, the tick box each one hangs on, and
// under "answers" which of our boxes stands for each of that form's own. A form's "others" says which
// of its boxes to carry over when a reader goes from it to that set, in the same tab.
//
// "text" is a fixed word instead of a box. "lead" puts words before the rest when its box is filled.
// "choose" with a spot in place of a field writes the mark there. A long answer in one of the
// agency's tall boxes runs over several lines. "big" starts them smaller than 11 in a low box. "small" lets the words go below 9 points where a line
// is too short for what it asks, such as 17 letters of a car's number. "hide", beside "words", names
// the form's own buttons to leave out when two of them share a name; the printed boxes under them stay.
//
// The box is hidden until this runs, so with JavaScript off the link to the blank form is what
// shows. The page also loads assets/keep-typing.js, after this file. The PDF library, the places
// file and the form are fetched only when the button is pressed. GA4 gets form_made with the
// form's name, nothing typed.
(function () {
  var here = (document.currentScript || {}).src || '';
  var LIBRARY = here.replace(/fill-form\.js.*$/, 'vendor/pdf-lib.min.js');
  var INK = [0, 0, 0.45], BIG = 11, SMALL = 9; // dark blue, so what was added is plain to see
  var library;

  function lib() {
    if (window.PDFLib) return Promise.resolve(window.PDFLib);
    if (!library) {
      library = new Promise(function (done, fail) {
        var s = document.createElement('script');
        s.src = LIBRARY;
        s.onload = function () { if (window.PDFLib) done(window.PDFLib); else fail(new Error('library')); };
        s.onerror = function () { s.remove(); fail(new Error('library')); };
        document.head.appendChild(s);
      });
      library.catch(function () { library = null; }); // the next press tries again
    }
    return library;
  }
  function get(url, kind) {
    return fetch(url).then(function (r) {
      if (!r.ok) throw new Error(url + ' ' + r.status);
      return r[kind]();
    });
  }

  // A problem the reader can put right: the words to show and the box they are about.
  function Fix(say, box) { this.say = say; this.box = box; }

  function same(a, b) {
    function plain(s) { return s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim(); }
    return !!plain(a) && plain(a) === plain(b);
  }

  function setUp(root) {
    var several = root.hasAttribute('data-fill-all'), where = root.getAttribute(several ? 'data-fill-all' : 'data-fill');
    var make = root.querySelector('[data-fill-make]'), err = root.querySelector('.nl-start-err');
    var ready = root.querySelector('[data-fill-ready]'), open = root.querySelector('[data-fill-open]');
    var share = root.querySelector('[data-fill-share]'), save = root.querySelector('[data-fill-save]');
    var label = make.textContent, made = null, address = '', edits = 0, uses = {};
    var given = null; // for several forms: which of our boxes stands for each box of the one being made

    function box(name) {
      if (given && given[name] && given[name].from) name = [].concat(given[name].from)[0];
      var q = '[data-word="' + name + '"]';
      return root.querySelector(q) || document.querySelector(q);
    }
    function called(name) {
      var el = box(name), l = document.querySelector('label[for="' + el.id + '"]');
      return l ? l.firstChild.textContent.trim() : name;
    }
    function filled(el) { // an empty tick box has a value too, and so does a list on its first choice
      if (el.type === 'checkbox') return el.checked;
      return el.type !== 'hidden' && (el.tagName === 'SELECT' ? el.selectedIndex > 0 : el.value);
    }
    function typed(name) {
      if (given && given[name]) return used(given[name]) ? words(given[name]) : '';
      if (given && !/^all-/.test(name)) return ''; // that form's own box, not asked here
      var el = box(name);
      if (el.type === 'checkbox') return el.checked ? 'yes' : '';
      return el.value.normalize('NFC').replace(/[ \t]+/g, ' ').trim();
    }
    function show(el) { // open the part the box is in
      var part = el.closest('[data-fill-part]');
      for (var d = el.closest('details'); d; d = d.parentElement.closest('details')) d.open = true;
      if (!part || !part.hidden) return;
      part.hidden = false;
      var b = root.querySelector('[data-fill-more="' + part.id + '"]');
      if (b) b.setAttribute('aria-expanded', 'true');
    }
    function say(text, el) {
      err.textContent = text;
      if (el) { show(el); el.setAttribute('aria-invalid', 'true'); el.focus(); }
    }
    function forget() { // the file no longer says what the boxes say
      edits++;
      made = null; ready.hidden = true;
      if (address) URL.revokeObjectURL(address);
      address = '';
    }

    function check(form) {
      form.need.forEach(function (n) { if (used(n) && !typed(n.box)) throw new Fix(n.say, box(n.box)); });
      form.differ.forEach(function (d) {
        if (same(words({ from: d.boxes[0] }), words({ from: d.boxes[1] }))) throw new Fix(d.say, box(d.boxes[1]));
      });
    }

    function used(place) { return !place.when || place.when.is.indexOf(typed(place.when.box)) > -1; }

    // The words for one place: one box, or several joined.
    function words(place) {
      if (place.text) return place.text;
      var text = [].concat(place.from).map(typed).filter(Boolean).join(place.between || ' ');
      if (text && place.lead && typed(place.lead.box)) text = place.lead.say + typed(place.lead.box) + ', ' + text;
      if (!place.as || !text) return text;
      if (place.as === 'initials') {
        var names = text.split(' ');
        return (names[0].charAt(0) + (names[1] ? names[names.length - 1].charAt(0) : '')).toUpperCase();
      }
      if (place.as === 'first-letter') return text.charAt(0).toUpperCase();
      var name = [].concat(place.from)[0], part = place.as;
      if (part === 'money' || part === 'sum') { // sum adds the boxes; money is one of them, both as 1,200.00
        var cents = [].concat(place.from).reduce(function (sum, one) {
          var amount = typed(one).replace(/[$,\s]/g, '');
          if (amount && !/^\d{1,9}(\.\d{1,2})?$/.test(amount)) throw new Fix('Type “' + called(one) + '” in dollars, like 1,200.', box(one));
          return sum + Math.round(amount * 100);
        }, 0);
        return (Math.floor(cents / 100) + '').replace(/\B(?=(\d{3})+$)/g, ',') + '.' + ('0' + cents % 100).slice(-2);
      }
      if (part === 'tax-year' || part === 'july') { // a town's tax year begins the July before
        if (!/^20\d\d$/.test(text)) throw new Fix('Type “' + called(name) + '” as four numbers, like 2027.', box(name));
        return part === 'july' ? String(text - 1) : text;
      }
      if (/^phone/.test(part)) {
        var n = text.replace(/\D/g, '').replace(/^1(?=\d{10}$)/, '');
        if (n.length !== 10) throw new Fix('Type “' + called(name) + '” with its area code, like 617-555-0119.', box(name));
        return { phone: n, 'phone-area': n.slice(0, 3), 'phone-start': n.slice(3, 6), 'phone-end': n.slice(6) }[part];
      }
      if (/^(street|house|road|city|state|zip|street-town|city-line)$/.test(part)) {
        var a = text.match(/^(.+?),\s*([^,]+?),?\s+([A-Za-z]{2})\.?,?\s+(\d{5})(?:-\d{4})?$/);
        if (!a) throw new Fix('Type “' + called(name) + '” with commas, like 48 Oak Road, Quincy, MA 02169.', box(name));
        var no = a[1].match(/^(\d\S*)\s+(.+)$/) || [0, '', a[1]];
        return { street: a[1], house: no[1], road: no[2], city: a[2], state: a[3].toUpperCase(), zip: a[4], 'street-town': a[1] + ', ' + a[2], 'city-line': a[2] + ', ' + a[3].toUpperCase() + ' ' + a[4] }[part];
      }
      if (part === 'month-year') {
        var m = text.match(/^(\d{1,2})\D+(\d{4})$/);
        if (!m || m[1] < 1 || m[1] > 12) throw new Fix('Type “' + called(name) + '” as a month and a year, like 1/2027.', box(name));
        return ('0' + m[1]).slice(-2) + m[2];
      }
      var d = text.match(/^(\d{1,2})\D+(\d{1,2})\D+(\d{4})$/);
      var day = d && new Date(+d[3], d[1] - 1, +d[2]);
      if (!day || day.getMonth() !== d[1] - 1 || day.getDate() !== +d[2] || day > new Date()) {
        throw new Fix('Type “' + called(name) + '” as month, day and year, like 3/14/1942.', box(name));
      }
      if (place.since && d[3] < place.since) throw new Fix(place.old, box(name));
      var month = ('0' + d[1]).slice(-2), date = ('0' + d[2]).slice(-2);
      return { month: month, day: date, year: d[3], date: month + '/' + date + '/' + d[3], digits: month + date + d[3] }[part];
    }

    // Those words, set as large as fits: {size, lines}.
    function fit(font, place) {
      var name = [].concat(place.from)[0], text = words(place), rows = place.rows || (Array.isArray(place.y) ? place.y.length : 1), several = rows > 1;
      if (!several) text = text.replace(/\s+/g, ' ');
      Array.from(text.replace(/\s/g, '')).forEach(function (c) {
        try { font.encodeText(c); } catch (e) {
          throw new Fix('We can’t print the letter “' + c + '” in “' + called(name) + '”. Type it a plainer way, or leave that box empty and write it in by hand.', box(name));
        }
      });
      if (place.letters && text.length > place.letters) throw new Fix('The form has room for ' + place.letters + ' letters in “' + called(name) + '”. Shorten it, or leave that box empty and write it in by hand.', box(name));
      for (var size = place.big || BIG; size >= (place.small || SMALL); size -= 0.5) {
        var lines = [];
        text.split('\n').forEach(function (part) {
          var line = '';
          part.trim().split(/\s+/).forEach(function (word) {
            var longer = line ? line + ' ' + word : word;
            if (several && line && font.widthOfTextAtSize(longer, size) > place.width) { lines.push(line); line = word; } else line = longer;
          });
          if (line) lines.push(line);
        });
        if (lines.length <= rows && lines.every(function (l) { return font.widthOfTextAtSize(l, size) <= place.width; })) return { size: size, lines: lines };
      }
      throw new Fix('“' + called(name) + '” is too long for its line on the form. Shorten it a little.', box(name));
    }

    // The mark is drawn as lines: the agency's own can need a font the viewer doesn't have.
    function tick(field) { field.check(); field.defaultUpdateAppearances(); }

    // Fills one of the form's own boxes. The words are drawn into the file, so any viewer shows them.
    function fill(L, fields, font, place) {
      var field = fields.getField(place.field), text = words(place);
      if (place.choose) {
        var mark = place.choose[text];
        if (mark && field.select) field.select(mark); else if (mark) tick(field);
        return;
      }
      if (place.tick) { tick(field); return; }
      var room = field.acroField.getWidgets()[0].getRectangle(), width = room.width - 4, own = {};
      for (var k in place) own[k] = place[k];
      own.width = width;
      own.letters = field.getMaxLength();
      own.rows = field.isMultiline() ? Math.max(1, Math.floor((room.height - 4) / (BIG * 1.2))) : 1;
      var set = fit(font, own);
      var line = set.lines.join('\n');
      for (var size = set.size; place.at && size >= (place.small || SMALL); size -= 0.5) { // each name under its own label, with spaces between
        line = '';
        place.from.forEach(function (name, i) {
          if (!typed(name)) return;
          while (font.widthOfTextAtSize(line, size) < place.at[i]) line += ' ';
          line += (line.slice(-1).trim() ? ' ' : '') + typed(name);
        });
        if (font.widthOfTextAtSize(line, size) <= width) { set.size = size; break; }
        line = set.lines.join('');
      }
      field.setText(line);
      field.acroField.setDefaultAppearance(INK.join(' ') + ' rg /Helv ' + set.size + ' Tf');
      field.updateAppearances(font);
    }

    // Takes out the hidden copy, the script that asks for a newer Acrobat to show it, and the
    // agency's seal on the untouched file, which filling it in would break.
    function plain(L, doc) {
      var has = doc.catalog.lookup(L.PDFName.of('AcroForm')), names = doc.catalog.lookup(L.PDFName.of('Names'));
      if (!has || !has.has(L.PDFName.of('XFA'))) return;
      has.delete(L.PDFName.of('XFA'));
      has.delete(L.PDFName.of('SigFlags'));
      doc.catalog.delete(L.PDFName.of('Perms'));
      if (names) names.delete(L.PDFName.of('JavaScript'));
    }

    // One of the agency's files, with the words for its places in it.
    function written(L, blank, places, hide) {
      return L.PDFDocument.load(blank, { updateMetadata: false }).then(function (doc) {
        return doc.embedFont(L.StandardFonts.Helvetica).then(function (font) {
          plain(L, doc);
          var pages = doc.getPages(), ink = L.rgb(INK[0], INK[1], INK[2]);
          (hide || []).forEach(function (name) {
            doc.getForm().getField(name).acroField.getWidgets().forEach(function (w) { w.setFlags(2); });
          });
          places.forEach(function (place) {
            if (!used(place) || !words(place) || (place['with'] && !typed(place['with']))) return;
            if (place.field) { fill(L, doc.getForm(), font, place); return; }
            if (place.choose) {
              var mark = place.choose[words(place)];
              if (mark) pages[place.page - 1].drawText(mark, { x: place.x, y: place.y, size: BIG, font: font, color: ink });
              return;
            }
            var set = fit(font, place), ys = [].concat(place.y);
            set.lines.forEach(function (line, i) {
              pages[place.page - 1].drawText(line, { x: place.x, y: ys[i], size: set.size, font: font, color: ink });
            });
          });
          return doc;
        });
      });
    }

    // Boxes can't move between files, so each one's looks are drawn on the page itself.
    function drawn(L, doc) {
      var name = L.PDFName.of;
      doc.getPages().forEach(function (page) {
        var all = page.node.Annots();
        for (var i = 0; all && i < all.size(); i++) {
          var one = all.lookup(i, L.PDFDict), flags = one.lookup(name('F')), looks = one.lookup(name('AP'));
          flags = flags ? flags.asNumber() : 0;
          if (one.get(name('Subtype')) !== name('Widget') || flags & 2 || !(flags & 4) || !looks) continue; // hidden, or a button that doesn't print
          looks = looks.get(name('N'));
          var kinds = doc.context.lookup(looks), state = one.lookup(name('AS'));
          if (kinds instanceof L.PDFDict) looks = state && kinds.get(state); // a tick box: ticked or not
          var form = looks && doc.context.lookup(looks);
          if (!form || !form.dict) continue;
          var at = one.lookup(name('Rect'), L.PDFArray).asRectangle(), own = form.dict.lookup(name('BBox'), L.PDFArray).asRectangle();
          page.pushOperators(L.pushGraphicsState(), L.translate(at.x - own.x, at.y - own.y), L.drawObject(page.node.newXObject('Box' + i, looks)), L.popGraphicsState());
        }
        page.node.delete(name('Annots'));
      });
      return doc;
    }

    // The first page of several: each form, and what is left to do with it, in the order to do it.
    function sheet(L, own, all, picked) {
      return Promise.all([own.embedFont(L.StandardFonts.Helvetica), own.embedFont(L.StandardFonts.HelveticaBold)]).then(function (fonts) {
        var page, y = 0;
        function line(text, size, bold, x, after) {
          var font = fonts[bold ? 1 : 0], row = '', rows = [];
          text.split(' ').forEach(function (word) {
            var longer = row ? row + ' ' + word : word;
            if (row && font.widthOfTextAtSize(longer, size) > 556 - x) { rows.push(row); row = word; } else row = longer;
          });
          rows.push(row);
          if (y - rows.length * size * 1.35 < 36) { page = own.addPage([612, 792]); y = 748; }
          rows.forEach(function (words) { page.drawText(words, { x: x, y: y, size: size, font: font }); y -= size * 1.35; });
          y -= after;
        }
        line(all.title, 18, true, 56, 4);
        line(all.lede, 11, false, 56, 10);
        picked.forEach(function (f, i) {
          given = f.answers;
          line((i + 1) + '. ' + f.name, 12.5, true, 56, 2);
          (f.pen ? [{ title: f.pen }] : []).concat(f.form.todo.filter(used)).forEach(function (t) {
            line(t.title + (t.detail ? '. ' + t.detail : /\.$/.test(t.title) ? '' : '.'), 10.5, false, 72, 3);
          });
          y -= 5;
        });
        given = null;
        line(all.foot, 9, false, 56, 0);
      });
    }

    // Several forms in one file.
    function together(L, all, picked, files) {
      return L.PDFDocument.create().then(function (own) {
        var turn = sheet(L, own, all, picked);
        function add(blank, places, hide) {
          return written(L, blank, places, hide).then(function (doc) {
            return own.copyPages(drawn(L, doc), doc.getPageIndices());
          }).then(function (pages) { pages.forEach(function (page) { own.addPage(page); }); });
        }
        picked.forEach(function (f, i) {
          turn = turn.then(function () { given = f.answers; return f.form.front && add(files[i][1], f.form.front.words); })
            .then(function () { return add(files[i][0], f.form.words, f.form.hide); });
        });
        return turn.then(function () { given = null; return own.save(); });
      });
    }

    function build(L, form, blank, cover) {
      return written(L, blank, form.words, form.hide).then(function (doc) {
        if (form.pages) { // these pages alone, in a file of their own
          return L.PDFDocument.create().then(function (own) {
            return own.copyPages(doc, form.pages.map(function (n) { return n - 1; })).then(function (pages) {
              pages.forEach(function (page) { own.addPage(page); });
              return own.save();
            });
          });
        }
        if (!cover) return doc.save();
        return written(L, cover, form.front.words).then(function (first) {
          return doc.copyPages(drawn(L, first), first.getPageIndices());
        }).then(function (pages) {
          pages.forEach(function (page, i) { doc.insertPage(i, page); });
          return doc.save();
        });
      });
    }

    // What is left to do, offered to the family page. Each to-do links back to this box.
    function left(form) {
      var old = ready.querySelector('.nl-fill-next'), near = root.closest('[id]'), today = new Date().toISOString().slice(0, 10);
      if (old) old.remove();
      if (form.others && !several) carry(form);
      if (!form.todo || !window.nlFamilyAdd) return;
      var tasks = form.todo.filter(used).map(function (t) {
        var day = t.due && document.getElementById(t.due).getAttribute('data-due');
        return { title: t.title, detail: t.detail, href: location.pathname + (near ? '#' + near.id : ''), due: day && day >= today ? day : '' };
      });
      var offer = tasks.length && nlFamilyAdd.offer({
        from: 'form-' + form.form, name: form.called, text: 'Put these on our family page',
        note: 'A private page your family shares. You pick which ones to keep. The form itself is not saved there.',
        items: function () { return { tasks: tasks }; }
      });
      if (!offer) return; // a browser that keeps nothing
      var next = document.createElement('div'), first = document.createElement('p');
      next.className = 'nl-fill-next';
      first.textContent = 'Save or print the form first.';
      next.appendChild(first);
      next.appendChild(offer);
      ready.appendChild(next);
    }

    // The way from one form to the set, with what was typed. It waits in this tab only.
    function carry(form) {
      var old = ready.querySelector('.nl-fill-others'), p = document.createElement('p'), a = document.createElement('a');
      if (old) old.remove();
      p.className = 'nl-fill-others';
      a.href = here.replace(/assets\/fill-form\.js.*$/, '') + 'paperwork.html#all-forms';
      a.textContent = 'Need other forms too? Your answers come along.';
      a.addEventListener('click', function () {
        var kept = {};
        Object.keys(form.others).forEach(function (to) {
          var whole = true, text = form.others[to].replace(/\{([^}]+)\}/g, function (all, name) { var t = typed(name); whole = whole && !!t; return t; });
          if (!whole) return;
          var names = to.split('+'), last = text.lastIndexOf(' ');
          if (!names[1]) kept[to] = text;
          else if (last > 0) { kept[names[0]] = text.slice(0, last); kept[names[1]] = text.slice(last + 1); }
        });
        try { sessionStorage.setItem('nl-all-forms', JSON.stringify(kept)); } catch (e) { return; }
        window.dispatchEvent(new Event('nl-all-forms')); // the set may be on this page
      });
      p.appendChild(a);
      ready.appendChild(p);
    }
    function brought() {
      var kept = {};
      try { kept = JSON.parse(sessionStorage.getItem('nl-all-forms')) || {}; sessionStorage.removeItem('nl-all-forms'); } catch (e) { /* none */ }
      Object.keys(kept).forEach(function (name) {
        var el = /^all-[a-z-]+$/.test(name) && box(name);
        if (!el || el.value) return;
        el.value = kept[name];
        el.dispatchEvent(new Event('input', { bubbles: true }));
      });
    }

    // Lines on the page that are for some answers only.
    function answer() {
      [].forEach.call(root.querySelectorAll('[data-fill-when]'), function (el) {
        el.hidden = !el.getAttribute('data-fill-when').split('&').every(function (part) {
          var ask = part.split('=');
          return ask[0].split('|').some(function (name) { return ask[1].split(',').indexOf(typed(name)) > -1; });
        });
      });
    }

    // Several forms: which are ticked, what they need, then one file.
    function all(set) {
      var folder = where.replace(/[^/]*$/, '') + 'forms/';
      var picked = set.forms.filter(function (f) { return typed(f.box); });
      if (!picked.length) throw new Fix(set.none, box(set.forms[0].box));
      set.need.forEach(function (n) { if (used(n) && !typed(n.box)) throw new Fix(n.say, box(n.box)); });
      picked.forEach(function (f) { if (!used(f)) throw new Fix(set.unsigned, box(f.box)); });
      return Promise.all(picked.map(function (f) { return get(folder + f.form + '.json', 'json'); })).then(function (forms) {
        picked = picked.map(function (f, i) { return { name: f.name, pen: f.pen, answers: f.answers, form: forms[i] }; });
        picked.forEach(function (f) { given = f.answers; check(f.form); });
        given = null;
        set.picked = picked;
        return Promise.all([lib()].concat(forms.map(function (f) {
          return Promise.all([get(folder + f.file, 'arrayBuffer'), f.front && get(folder + f.front.file, 'arrayBuffer')]);
        })));
      }).then(function (got) { return together(got[0], set, picked, got.slice(1)); });
    }
    function rest(set) { // every form's to-dos, handed over together
      var todo = [];
      set.picked.forEach(function (f) {
        given = f.answers;
        todo = todo.concat(f.form.todo.filter(used).map(function (t) { return { title: t.title, detail: t.detail }; }));
      });
      given = null;
      left({ form: set.form, called: set.called, todo: todo });
    }

    make.addEventListener('click', function () {
      if (make.getAttribute('aria-disabled') === 'true') return;
      forget();
      say('');
      make.setAttribute('aria-disabled', 'true');
      make.textContent = 'Making it...';
      var turn = edits, folder = where.replace(/[^/]*$/, ''), form;
      get(where.replace(/\{(.+)\}/, function (all, name) { return typed(name); }), 'json').then(function (f) {
        form = f;
        if (several) return all(form);
        form.words.concat(form.front ? form.front.words : []).forEach(function (w) { [].concat(w.from || [], w.when ? w.when.box : [], w.lead ? w.lead.box : []).forEach(function (n) { uses[n] = true; }); });
        check(form);
        return Promise.all([lib(), get(folder + form.file, 'arrayBuffer'), form.front && get(folder + form.front.file, 'arrayBuffer')]);
      }).then(function (got) { return several ? got : build(got[0], form, got[1], got[2]); }).then(function (bytes) {
        if (turn !== edits) return; // something was changed while it was being made
        made = new File([bytes], form.saveAs, { type: 'application/pdf' });
        address = URL.createObjectURL(made);
        open.href = save.href = address;
        save.setAttribute('download', form.saveAs);
        var shares = false;
        try { shares = !!(navigator.canShare && navigator.canShare({ files: [made] })); } catch (e) { shares = false; }
        share.hidden = !shares;
        save.hidden = shares;
        if (several) rest(form); else left(form);
        ready.hidden = false;
        ready.focus();
        if (window.gtag) gtag('event', 'form_made', { form: form.form });
      }).catch(function (e) {
        given = null;
        if (e instanceof Fix) say(e.say, e.box);
        else say('We couldn’t make the file here. Your words are still in the boxes. You can open the blank form with the link below.');
      }).then(function () {
        make.removeAttribute('aria-disabled');
        make.textContent = label;
      });
    });

    // The family's own people, one button each, above the helper's boxes.
    var used_by = [];
    function people() {
      var list = [];
      try { list = JSON.parse(sessionStorage.getItem('nl-fam-people')) || []; } catch (e) { /* none */ }
      return Array.isArray(list) ? list.slice(0, 6) : [];
    }
    function put(name, value) {
      var el = name && box(name);
      if (!el) return;
      el.setAttribute('autocomplete', 'off'); // or the browser itself puts it back on a later visit in this tab
      el.value = value || '';
      if (used_by.indexOf(el) < 0) used_by.push(el);
      el.dispatchEvent(new Event('input', { bubbles: true }));
    }
    function offerPeople() {
      var list = people();
      if (!list.length) return;
      (root.getAttribute('data-fill-people') || '').split(';').filter(Boolean).forEach(function (group) {
        var ask = group.split(','), names = ask[0].split('+'), at = box(names[0]).closest('.nl-field');
        while (at.parentNode !== root && !at.parentNode.matches('[data-fill-part], [data-fill-when]')) at = at.parentNode;
        var line = document.createElement('div'), row = document.createElement('div'), head = document.createElement('p'), note = document.createElement('p');
        line.className = 'nl-fill-people'; row.className = 'nl-fill-more'; head.className = note.className = 'nl-fill-note';
        head.textContent = 'From your family page:';
        note.textContent = 'On a shared computer, sign out or close this tab when you’re done.';
        list.forEach(function (p) {
          var b = document.createElement('button'), parts = String(p.name).trim().split(/\s+/);
          b.type = 'button'; b.className = 'nl-link-btn'; b.textContent = 'Use ' + p.name;
          b.addEventListener('click', function () {
            put(names[0], names[1] ? parts[0] : p.name);
            put(names[1], parts.slice(1).join(' '));
            put(ask[1], p.phone);
            box(names[0]).focus();
          });
          row.appendChild(b);
        });
        line.appendChild(head); line.appendChild(row); line.appendChild(note);
        at.parentNode.insertBefore(line, at);
      });
    }
    // Back after signing out: the browser may bring this page back as it was, names and all.
    window.addEventListener('pageshow', function (ev) {
      if (!ev.persisted || people().length) return;
      [].forEach.call(root.querySelectorAll('.nl-fill-people'), function (el) { el.remove(); });
      used_by.splice(0).forEach(function (el) { el.value = ''; el.dispatchEvent(new Event('input', { bubbles: true })); });
    });

    share.addEventListener('click', function () {
      if (made) navigator.share({ files: [made] }).catch(function (e) {
        if (e && e.name !== 'AbortError') { share.hidden = true; save.hidden = false; }
      });
    });
    root.addEventListener('click', function (ev) {
      var b = ev.target.closest('[data-fill-more]');
      if (!b) return;
      var part = document.getElementById(b.getAttribute('data-fill-more'));
      part.hidden = !part.hidden;
      b.setAttribute('aria-expanded', String(!part.hidden));
      if (!part.hidden) part.querySelector('input, textarea').focus();
    });
    document.addEventListener('input', function (ev) {
      var own = root.contains(ev.target); // or another form's box that this one was made with
      if (!own && !uses[ev.target.getAttribute('data-word')]) return;
      ev.target.removeAttribute('aria-invalid');
      err.textContent = '';
      forget();
      if (own && filled(ev.target)) show(ev.target); // words put back after a reload
      answer();
    });
    [].forEach.call(root.querySelectorAll('[data-word]'), function (el) { if (filled(el)) show(el); });
    [].forEach.call(root.querySelectorAll('[data-fill-when]'), function (el) {
      el.getAttribute('data-fill-when').split('&').forEach(function (part) { part.split('=')[0].split('|').forEach(function (name) { uses[name] = true; }); });
    });
    answer();
    offerPeople();
    if (several) { brought(); window.addEventListener('nl-all-forms', brought); }
    root.hidden = false;
  }

  if (!window.Promise || !window.fetch || !window.File) return; // the blank form's link stays
  [].forEach.call(document.querySelectorAll('[data-fill], [data-fill-all]'), setUp);
})();
