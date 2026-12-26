/* Starts the page scripts. Each starter does nothing on a page that has none of its parts. */
(function () {
  'use strict';
  var lang = document.documentElement.lang === 'id' ? 'id' : 'en';
  if (window.startArstechSite) window.startArstechSite(lang);
  if (window.startArstechAscii) window.startArstechAscii();
  if (window.startArstechFlow) window.startArstechFlow();

  function sectionFor(hash) {
    try {
      return document.getElementById(decodeURIComponent(hash.slice(1)));
    } catch (error) {
      return null; // a malformed fragment is not a section
    }
  }

  // A smooth scroll to a section passes the services list, which opens its panels on the way and grows,
  // so it stops short of the section. Section links jump straight there instead, below the fixed header.
  function jumpTo(hash) {
    var target = hash && sectionFor(hash);
    if (!target) return null;
    var header = document.querySelector('.header');
    var offset = (header ? header.getBoundingClientRect().height : 0) + 16;
    window.scrollTo({ top: target.getBoundingClientRect().top + window.pageYOffset - offset, behavior: 'instant' });
    return target;
  }

  // The click moves focus to the section too, so a skip link leaves the keyboard inside the section it skipped to.
  document.addEventListener('click', function (event) {
    var link = event.target.closest ? event.target.closest('a[href^="#"]') : null;
    // Modified and non-primary clicks keep the browser's own behaviour: a new tab or window.
    if (!link || !link.hash || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    var target = jumpTo(link.hash);
    if (!target) return;
    event.preventDefault();
    history.pushState(null, '', link.hash);
    if (!target.hasAttribute('tabindex')) target.setAttribute('tabindex', '-1');
    target.focus({ preventScroll: true });
  });

  // A link from another page (/#contact) lands on the section once the page has settled. Until then the
  // browser's own smooth scroll to the fragment is switched off.
  var landing = location.hash;
  if (landing) document.documentElement.style.scrollBehavior = 'auto';
  window.addEventListener('load', function () {
    if (!landing) return;
    window.setTimeout(function () {
      jumpTo(landing);
      document.documentElement.style.scrollBehavior = '';
    }, 400);
  });
})();
