// Contact files, made in the browser: one person, in the form phones and address books open.
//   nlContact({ name: 'Grace Obi', title: 'Home health aide', phone: '508-555-0142', email: '' })
// Used by the family page. Nothing is sent anywhere.
window.nlContact = function (who) {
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
  var name = esc(who.name);
  // The name goes whole in the first-name part: which word is the last name would be a guess.
  var lines = ['BEGIN:VCARD', 'VERSION:3.0', fold('N:;' + name + ';;;'), fold('FN:' + name)];
  [['TITLE', who.title], ['TEL', who.phone], ['EMAIL', who.email]].forEach(function (x) { if (x[1]) lines.push(fold(x[0] + ':' + esc(x[1]))); });
  lines.push('END:VCARD', '');
  var a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([lines.join('\r\n')], { type: 'text/vcard' }));
  // Plain letters only: some browsers drop a file name that has an accent in it.
  var plain = who.name.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
  a.download = (plain || 'contact') + '.vcf';
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(function () { URL.revokeObjectURL(a.href); }, 10000);
};
