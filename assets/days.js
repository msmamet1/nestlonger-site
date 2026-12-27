// Counts days from the date on a letter, for a page that says when an answer is due. A page loads it
// just before its own script. Nothing here is sent anywhere.
//
//   nlDays.read('12/18/2026')   that day, or null when it isn't a real one or hasn't come yet
//   nlDays.add(day, 60)         60 calendar days later
//   nlDays.today()              today, on the reader's own clock
//   nlDays.working(day)         that day, or the working day before it when state offices are shut
//   nlDays.shut(day)            'a Sunday', 'a state holiday', or '' when they are open
//   nlDays.words(day)           'February 16, 2027'; with 'short', 'December 28' in this same year;
//                               with 'day', 'Friday, February 12'
//   nlDays.iso(day)             '2027-02-16', for data-due
//   nlDays.by(day, 'short')     the day in words, and the working day to aim for when it falls on a
//                               day offices are shut: 'February 14, 2027. That’s a Sunday, so aim for
//                               Friday, February 12'
//   nlDays.date('4/1/2027')     any real day, past or to come, for a date that lies ahead
//   nlDays.letters              each letter that has a last day: how long it gives (days or months; "then" is
//                               the second limit when the first is over), the to-do, and the phone to call late.
//                               The benefits check and the family page both read it, so a rule is changed here only
//   nlDays.answer('mh', day)    for that letter and its date: last (the day), left (days until it), late (true when
//                               the first limit is over) and due (the day for the to-do, never one offices are shut).
//                               With '' the day itself is the last one
//
// Holidays are the state's (M.G.L. c. 4, s. 7, Eighteenth), worked out for any year. Suffolk County's
// two are left out, because state offices stay open on them.
(function () {
  function at(y, m, d) { return new Date(y, m, d); }
  function nth(y, m, weekday, n) { // the nth of that weekday in a month; n = 0 is the last one
    var first = at(y, m, 1).getDay(), d = 1 + (weekday - first + 7) % 7 + 7 * ((n || 5) - 1);
    return d > at(y, m + 1, 0).getDate() ? d - 7 : d;
  }
  function holiday(day) {
    var y = day.getFullYear(), m = day.getMonth(), d = day.getDate(), w = day.getDay();
    function fixed(month, date) { // on a Sunday, the day after is the holiday
      var it = at(y, month, date);
      if (it.getDay() === 0) it = at(y, month, date + 1);
      return it.getMonth() === m && it.getDate() === d;
    }
    if (fixed(0, 1) || fixed(5, 19) || fixed(6, 4) || fixed(10, 11) || fixed(11, 25)) return true;
    return [[0, 1, 3], [1, 1, 3], [3, 1, 3], [4, 1, 0], [8, 1, 1], [9, 1, 2], [10, 4, 4]].some(function (h) {
      return m === h[0] && w === h[1] && d === nth(y, h[0], h[1], h[2]);
    });
  }
  function shut(day) {
    if (day.getDay() === 0) return 'a Sunday';
    if (day.getDay() === 6) return 'a Saturday';
    return holiday(day) ? 'a state holiday' : '';
  }
  function add(day, n) { return at(day.getFullYear(), day.getMonth(), day.getDate() + n); }
  function working(day) { while (shut(day)) day = add(day, -1); return day; }
  function today() { var now = new Date(); return at(now.getFullYear(), now.getMonth(), now.getDate()); }
  function words(day, how) {
    var show = { month: 'long', day: 'numeric' };
    if (how === 'day') show.weekday = 'long';
    else if (how !== 'short' || day.getFullYear() !== today().getFullYear()) show.year = 'numeric';
    return day.toLocaleDateString('en-US', show);
  }
  function iso(day) { return day.getFullYear() + '-' + ('0' + (day.getMonth() + 1)).slice(-2) + '-' + ('0' + day.getDate()).slice(-2); }
  function date(text) {
    var d = text.trim().match(/^(\d{1,2})\D+(\d{1,2})\D+(\d{4})$/), day = d && at(+d[3], d[1] - 1, +d[2]);
    return day && day.getMonth() === d[1] - 1 && day.getDate() === +d[2] ? day : null;
  }
  function months(day, n) { // the same day of the month, or its last when it has no such day
    var last = at(day.getFullYear(), day.getMonth() + n + 1, 0);
    return at(last.getFullYear(), last.getMonth(), Math.min(day.getDate(), last.getDate()));
  }
  var HEARING = '(617) 847-1200', HOME = 'Send the appeal about the nursing home’s letter';
  var letters = {
    renew: { days: 45, todo: 'Send the MassHealth renewal form back', phone: '(800) 841-2900' },
    mh: { days: 60, todo: 'Send the appeal to MassHealth', phone: HEARING },
    home30: { days: 30, todo: HOME, phone: HEARING },
    home14: { days: 14, todo: HOME, phone: HEARING }, // under 30 days' notice, an emergency, or not taken back
    snap: { days: 90, todo: 'Send the appeal to DTA about SNAP', phone: '(617) 348-5321' },
    pfml: { days: 10, todo: 'Send the appeal to Paid Family and Medical Leave', phone: '(833) 344-7365' },
    hcp: { days: 14, todo: 'Ask the home care agency for a review', phone: '800-243-4636' },
    town: { months: 3, todo: 'Send the appeal to the Appellate Tax Board', phone: '(617) 727-3100' },
    med: { days: 120, todo: 'Send the appeal to Medicare', phone: '800-633-4227' },
    ssa: { days: 60, todo: 'Send the appeal to Social Security', phone: '800-772-1213' },
    // Two days count here: 30 to keep the check whole, then 60 to appeal. Past the first, the second is the day.
    over: { days: 30, then: 60, todo: 'Answer Social Security about the overpayment', phone: '800-772-1213' },
    va: { months: 12, todo: 'Send the appeal to the VA', phone: '800-827-1000' }
  };
  function answer(which, day) {
    var x = letters[which] || { days: 0 }, last = x.months ? months(day, x.months) : add(day, x.days), late = !!x.then && last < today(), aim;
    if (late) last = add(day, x.then);
    aim = working(last);
    return { last: last, left: Math.round((last - today()) / 864e5), late: late, due: iso(aim < today() ? last : aim) };
  }
  window.nlDays = {
    add: add, shut: shut, today: today, words: words, working: working,
    read: function (text) { var day = date(text); return day && day <= today() ? day : null; },
    date: date, iso: iso, letters: letters, answer: answer,
    by: function (day, how) {
      var why = shut(day), aim = working(day);
      if (!why) return words(day, how);
      return words(day, how) + '. That’s ' + why + ', so ' + (aim < today() ? 'fax it now' : 'aim for ' + words(aim, 'day'));
    }
  };
})();
