// Calendar files, made in the browser: all-day entries any phone or computer calendar opens.
//   nlCalendar('to-do.ics', 'Family page', [{ uid: 'to-do-7', day: new Date(2027, 0, 4), title: 'Call', note: 'Ask about rides' }])
// Used by the family page and the coming home list. Nothing is sent anywhere.
window.nlCalendar = function (file, from, entries) {
  function two(n) { return (n < 10 ? '0' : '') + n; }
  function stamp(d) { return d.getFullYear() + two(d.getMonth() + 1) + two(d.getDate()); }
  function esc(t) { return t.replace(/\\/g, '\\\\').replace(/([,;])/g, '\\$1').replace(/\r?\n/g, '\\n'); }
  // A line holds 75 bytes at most; the rest goes on lines that start with a space.
  function fold(line) {
    var parts = [], cut = '';
    Array.from(line).forEach(function (ch) {
      if (new Blob([cut + ch]).size > 73) { parts.push(cut); cut = ' '; }
      cut += ch;
    });
    return parts.concat(cut).join('\r\n');
  }
  var lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//NestLonger//' + from + '//EN'];
  entries.forEach(function (e) {
    var d = e.day;
    lines.push('BEGIN:VEVENT', 'UID:' + e.uid + '@nestlonger.com', 'DTSTAMP:' + new Date().toISOString().replace(/[-:]|\.\d+/g, ''),
      'DTSTART;VALUE=DATE:' + stamp(d), 'DTEND;VALUE=DATE:' + stamp(new Date(d.getFullYear(), d.getMonth(), d.getDate() + 1)),
      fold('SUMMARY:' + esc(e.title)), fold('DESCRIPTION:' + esc(e.note)), 'TRANSP:TRANSPARENT', 'END:VEVENT');
  });
  lines.push('END:VCALENDAR', '');
  var a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([lines.join('\r\n')], { type: 'text/calendar' }));
  a.download = file;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(function () { URL.revokeObjectURL(a.href); }, 10000);
};
