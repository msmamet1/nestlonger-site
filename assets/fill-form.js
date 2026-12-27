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
// with data-fill-when="sign=yes" (or "sign=no,power") shows only for those answers. "as" turns a
// date typed as 3/14/1942 into the form's own way (date, month, day, year) or a name into its
// initials. "front" is a second PDF, such as a fax cover sheet, with its own "words"; its pages go
// first in the same file.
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
    var where = root.getAttribute('data-fill');
    var make = root.querySelector('[data-fill-make]'), err = root.querySelector('.nl-start-err');
    var ready = root.querySelector('[data-fill-ready]'), open = root.querySelector('[data-fill-open]');
    var share = root.querySelector('[data-fill-share]'), save = root.querySelector('[data-fill-save]');
    var label = make.textContent, made = null, address = '', edits = 0, uses = {};

    function box(name) {
      var q = '[data-word="' + name + '"]';
      return root.querySelector(q) || document.querySelector(q);
    }
    function called(name) {
      var el = box(name), l = document.querySelector('label[for="' + el.id + '"]');
      return l ? l.firstChild.textContent.trim() : name;
    }
    function typed(name) { return box(name).value.normalize('NFC').replace(/[ \t]+/g, ' ').trim(); }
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
      form.need.forEach(function (n) { if (!typed(n.box)) throw new Fix(n.say, box(n.box)); });
      form.differ.forEach(function (d) {
        if (same(typed(d.boxes[0]), typed(d.boxes[1]))) throw new Fix(d.say, box(d.boxes[1]));
      });
    }

    function used(place) { return !place.when || place.when.is.indexOf(typed(place.when.box)) > -1; }

    // The words for one place: one box, or several joined.
    function words(place) {
      var text = [].concat(place.from).map(typed).filter(Boolean).join(place.between || ' ');
      if (!place.as || !text) return text;
      if (place.as === 'initials') {
        var names = text.split(' ');
        return (names[0].charAt(0) + (names[1] ? names[names.length - 1].charAt(0) : '')).toUpperCase();
      }
      var name = [].concat(place.from)[0], d = text.match(/^(\d{1,2})\D+(\d{1,2})\D+(\d{4})$/);
      var day = d && new Date(+d[3], d[1] - 1, +d[2]);
      if (!day || day.getMonth() !== d[1] - 1 || day.getDate() !== +d[2] || day > new Date()) {
        throw new Fix('Type “' + called(name) + '” as month, day and year, like 3/14/1942.', box(name));
      }
      var month = ('0' + d[1]).slice(-2), date = ('0' + d[2]).slice(-2);
      return { month: month, day: date, year: d[3], date: month + '/' + date + '/' + d[3] }[place.as];
    }

    // Those words, set as large as fits: {size, lines}.
    function fit(font, place) {
      var name = [].concat(place.from)[0], text = words(place), several = Array.isArray(place.y), rows = several ? place.y.length : 1;
      if (!several) text = text.replace(/\s+/g, ' ');
      Array.from(text.replace(/\s/g, '')).forEach(function (c) {
        try { font.encodeText(c); } catch (e) {
          throw new Fix('We can’t print the letter “' + c + '” in “' + called(name) + '”. Type it a plainer way, or leave that box empty and write it in by hand.', box(name));
        }
      });
      if (place.letters && text.length > place.letters) throw new Fix('The form has room for ' + place.letters + ' letters in “' + called(name) + '”. Shorten it, or leave that box empty and write it in by hand.', box(name));
      for (var size = BIG; size >= SMALL; size -= 0.5) {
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

    // Fills one of the form's own boxes. The words are drawn into the file, so any viewer shows them.
    function fill(L, fields, font, place) {
      var field = fields.getField(place.field), text = words(place);
      if (place.choose) {
        var mark = place.choose[text];
        if (mark && field.select) field.select(mark); else if (mark) field.check();
        return;
      }
      var width = field.acroField.getWidgets()[0].getRectangle().width - 4;
      var set = fit(font, { from: place.from, between: place.between, as: place.as, width: width, letters: field.getMaxLength() });
      field.setText(set.lines.join(''));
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
    function written(L, blank, places) {
      return L.PDFDocument.load(blank, { updateMetadata: false }).then(function (doc) {
        return doc.embedFont(L.StandardFonts.Helvetica).then(function (font) {
          plain(L, doc);
          var pages = doc.getPages(), ink = L.rgb(INK[0], INK[1], INK[2]);
          places.forEach(function (place) {
            if (!used(place) || !words(place) || (place['with'] && !typed(place['with']))) return;
            if (place.field) { fill(L, doc.getForm(), font, place); return; }
            var set = fit(font, place), ys = [].concat(place.y);
            set.lines.forEach(function (line, i) {
              pages[place.page - 1].drawText(line, { x: place.x, y: ys[i], size: set.size, font: font, color: ink });
            });
          });
          return doc;
        });
      });
    }

    function build(L, form, blank, cover) {
      return written(L, blank, form.words).then(function (doc) {
        if (!cover) return doc.save();
        return written(L, cover, form.front.words).then(function (first) {
          // Boxes can't move between files, so what was filled in is drawn on the page itself.
          var fields = first.getForm(), pages = first.getPages(), name = L.PDFName.of;
          form.front.words.forEach(function (place, i) {
            if (!place.field || !used(place) || !words(place)) return;
            var widget = fields.getField(place.field).acroField.getWidgets()[0], at = widget.getRectangle();
            var looks = widget.dict.lookup(name('AP')).get(name('N')), kinds = first.context.lookup(looks);
            if (kinds instanceof L.PDFDict) looks = kinds.get(widget.getAppearanceState()); // a tick box: ticked or not
            pages.forEach(function (page) {
              if (!looks || page.ref !== widget.P()) return;
              var key = page.node.newXObject('Box' + i, looks);
              page.pushOperators(L.pushGraphicsState(), L.translate(at.x, at.y), L.drawObject(key), L.popGraphicsState());
            });
          });
          pages.forEach(function (page) { page.node.delete(name('Annots')); });
          return doc.copyPages(first, first.getPageIndices());
        }).then(function (pages) {
          pages.forEach(function (page, i) { doc.insertPage(i, page); });
          return doc.save();
        });
      });
    }

    // Lines on the page that are for some answers only.
    function answer() {
      [].forEach.call(root.querySelectorAll('[data-fill-when]'), function (el) {
        var ask = el.getAttribute('data-fill-when').split('=');
        el.hidden = ask[1].split(',').indexOf(typed(ask[0])) < 0;
      });
    }

    make.addEventListener('click', function () {
      if (make.getAttribute('aria-disabled') === 'true') return;
      forget();
      say('');
      make.setAttribute('aria-disabled', 'true');
      make.textContent = 'Making it...';
      var turn = edits, folder = where.replace(/[^/]*$/, ''), form;
      get(where, 'json').then(function (f) {
        form = f;
        form.words.concat(form.front ? form.front.words : []).forEach(function (w) { [].concat(w.from).forEach(function (n) { uses[n] = true; }); });
        check(form);
        return Promise.all([lib(), get(folder + form.file, 'arrayBuffer'), form.front && get(folder + form.front.file, 'arrayBuffer')]);
      }).then(function (got) { return build(got[0], form, got[1], got[2]); }).then(function (bytes) {
        if (turn !== edits) return; // something was changed while it was being made
        made = new File([bytes], form.saveAs, { type: 'application/pdf' });
        address = URL.createObjectURL(made);
        open.href = save.href = address;
        save.setAttribute('download', form.saveAs);
        var shares = false;
        try { shares = !!(navigator.canShare && navigator.canShare({ files: [made] })); } catch (e) { shares = false; }
        share.hidden = !shares;
        save.hidden = shares;
        ready.hidden = false;
        ready.focus();
        if (window.gtag) gtag('event', 'form_made', { form: form.form });
      }).catch(function (e) {
        if (e instanceof Fix) say(e.say, e.box);
        else say('We couldn’t make the file here. Your words are still in the boxes. You can open the blank form with the link below.');
      }).then(function () {
        make.removeAttribute('aria-disabled');
        make.textContent = label;
      });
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
      if (own && ev.target.value) show(ev.target); // words put back after a reload
      answer();
    });
    [].forEach.call(root.querySelectorAll('[data-word]'), function (el) { if (el.value) show(el); });
    answer();
    root.hidden = false;
  }

  if (!window.Promise || !window.fetch || !window.File) return; // the blank form's link stays
  [].forEach.call(document.querySelectorAll('[data-fill]'), setUp);
})();
