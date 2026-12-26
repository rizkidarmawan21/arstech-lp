/* Starts the page scripts. Each starter does nothing on a page that has none of its parts. */
(function () {
  'use strict';
  var lang = document.documentElement.lang === 'id' ? 'id' : 'en';
  if (window.startArstechSite) window.startArstechSite(lang);
  if (window.startArstechAscii) window.startArstechAscii();
  if (window.startArstechFlow) window.startArstechFlow();
})();
