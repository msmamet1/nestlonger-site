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
    var label = make.textContent, made = null, address = '', edits = 0;

    function box(name) { return root.querySelector('[data-word="' + name + '"]'); }
    function called(name) {
      var el = box(name), l = root.querySelector('label[for="' + el.id + '"]');
      return l ? l.firstChild.textContent.trim() : name;
    }
    function typed(name) { return box(name).value.normalize('NFC').replace(/[ \t]+/g, ' ').trim(); }
    function show(el) { // open the part the box is in
      var part = el.closest('[data-fill-part]');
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

    // The words of one box, set as large as fits: {size, lines}.
    function fit(font, place) {
      var name = place.from, text = typed(name), several = Array.isArray(place.y), rows = several ? place.y.length : 1;
      if (!several) text = text.replace(/\s+/g, ' ');
      Array.from(text.replace(/\s/g, '')).forEach(function (c) {
        try { font.encodeText(c); } catch (e) {
          throw new Fix('We can’t print the letter “' + c + '” in “' + called(name) + '”. Type it a plainer way, or leave that box empty and write it in by hand.', box(name));
        }
      });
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

    function build(L, form, blank) {
      return L.PDFDocument.load(blank, { updateMetadata: false }).then(function (doc) {
        return doc.embedFont(L.StandardFonts.Helvetica).then(function (font) {
          var pages = doc.getPages(), ink = L.rgb(INK[0], INK[1], INK[2]);
          form.words.forEach(function (place) {
            if (!typed(place.from) || (place['with'] && !typed(place['with']))) return;
            var set = fit(font, place), ys = [].concat(place.y);
            set.lines.forEach(function (line, i) {
              pages[place.page - 1].drawText(line, { x: place.x, y: ys[i], size: set.size, font: font, color: ink });
            });
          });
          return doc.save();
        });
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
        check(form);
        return Promise.all([lib(), get(folder + form.file, 'arrayBuffer')]);
      }).then(function (got) { return build(got[0], form, got[1]); }).then(function (bytes) {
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
    root.addEventListener('input', function (ev) {
      ev.target.removeAttribute('aria-invalid');
      err.textContent = '';
      forget();
      if (ev.target.value) show(ev.target); // words put back after a reload
    });
    [].forEach.call(root.querySelectorAll('[data-word]'), function (el) { if (el.value) show(el); });
    root.hidden = false;
  }

  if (!window.Promise || !window.fetch || !window.File) return; // the blank form's link stays
  [].forEach.call(document.querySelectorAll('[data-fill]'), setUp);
})();
