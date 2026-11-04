// Small helpers only: current year and copy-to-clipboard for the email address.
document.querySelectorAll('[data-year]').forEach(function (el) {
  el.textContent = new Date().getFullYear();
});

document.querySelectorAll('[data-copy]').forEach(function (btn) {
  btn.addEventListener('click', function () {
    var text = btn.getAttribute('data-copy');
    var done = function () {
      var old = btn.textContent;
      btn.textContent = 'Copied';
      setTimeout(function () { btn.textContent = old; }, 1600);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, function () {});
    }
  });
});

// Projects page: filter the cards by category. The buttons stay hidden without JavaScript,
// so the page then simply shows every project. The choice is kept in the address (#sports).
(function () {
  var bar = document.querySelector('[data-filter-bar]');
  if (!bar) return;
  var buttons = bar.querySelectorAll('[data-filter]');
  var cards = document.querySelectorAll('.card[data-category]');
  function apply(cat) {
    if (!bar.querySelector('[data-filter="' + cat + '"]')) cat = 'all';
    buttons.forEach(function (b) { b.setAttribute('aria-pressed', b.getAttribute('data-filter') === cat ? 'true' : 'false'); });
    cards.forEach(function (c) { c.hidden = cat !== 'all' && c.getAttribute('data-category') !== cat; });
  }
  buttons.forEach(function (b) {
    b.addEventListener('click', function () {
      var cat = b.getAttribute('data-filter');
      history.replaceState(null, '', cat === 'all' ? location.pathname : '#' + cat);
      apply(cat);
    });
  });
  bar.hidden = false;
  apply(location.hash.slice(1) || 'all');
})();
