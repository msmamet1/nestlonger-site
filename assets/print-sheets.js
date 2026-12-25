// Prints one sheet at a time. A sheet is <section class="nl-sheet" id="sheet-NAME"> and its
// button carries data-print="NAME". Without JavaScript the page reads and prints whole, and
// the buttons stay hidden. A list marked data-short shows three lines on screen, all on paper.
// Styles are under PRINT SHEETS in styles.css. Sends the sheet's name to GA4, nothing else.
(function () {
  var body = document.body, buttons = document.querySelectorAll('[data-print]');
  function clear() {
    body.classList.remove('nl-sheet-print');
    [].forEach.call(document.querySelectorAll('.nl-sheet.is-printing'), function (s) { s.classList.remove('is-printing'); });
    [].forEach.call(document.querySelectorAll('.nl-sheet-copy'), function (c) { c.remove(); });
  }
  [].forEach.call(document.querySelectorAll('.nl-sheet [data-short]'), function (list) {
    var more = document.createElement('button');
    more.type = 'button';
    more.className = 'nl-sheet-more';
    more.textContent = 'Show all ' + list.children.length + ' lines';
    list.classList.add('nl-sheet-short');
    list.parentNode.insertBefore(more, list.nextSibling);
    more.addEventListener('click', function () { list.classList.remove('nl-sheet-short'); more.remove(); });
  });
  [].forEach.call(buttons, function (b) {
    b.parentNode.hidden = false;
    b.addEventListener('click', function () {
      clear();
      var name = b.getAttribute('data-print'), sheet = document.getElementById('sheet-' + name);
      var day = sheet.querySelector('.nl-sheet-day'), days = +b.getAttribute('data-days') || 1;
      for (var i = 1; i < days; i++) {
        var copy = day.cloneNode(true);
        copy.classList.add('nl-sheet-copy');
        sheet.insertBefore(copy, day.nextSibling);
      }
      sheet.classList.add('is-printing');
      body.classList.add('nl-sheet-print');
      if (window.gtag) gtag('event', b.getAttribute('data-event') || 'sheet_print', { sheet: name });
      window.print();
    });
  });
  window.addEventListener('afterprint', clear);
})();
