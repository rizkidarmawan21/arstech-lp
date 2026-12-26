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
    if (!target) return false;
    var header = document.querySelector('.header');
    var offset = (header ? header.getBoundingClientRect().height : 0) + 16;
    window.scrollTo({ top: target.getBoundingClientRect().top + window.pageYOffset - offset, behavior: 'instant' });
    return true;
  }

  document.addEventListener('click', function (event) {
    var link = event.target.closest ? event.target.closest('a[href^="#"]') : null;
    if (!link || !link.hash || !jumpTo(link.hash)) return;
    event.preventDefault();
    history.pushState(null, '', link.hash);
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
