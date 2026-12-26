/* Arstech new homepage: service texts for the accordion preview, and the working-method tabs. */
(function () {
  'use strict';
  function set(list, base) {
    var out = {};
    list.forEach(function (item, i) {
      out['cap-panel-' + (i + 1)] = Object.assign({}, base, { cta: item[0], type: item[1] });
    });
    return out;
  }
  window.arstechExamples = {
    id: set([
      ['Konsultasikan aplikasi bisnis', 'Aplikasi bisnis'], ['Konsultasikan website', 'Website'], ['Konsultasikan integrasi sistem', 'Integrasi sistem'],
      ['Konsultasikan otomasi', 'Otomasi dan AI'], ['Konsultasikan perawatan sistem', 'Perawatan sistem']
    ], { rows: [] }),
    en: set([
      ['Ask about business apps', 'Business apps'], ['Ask about websites', 'Websites'], ['Ask about system integration', 'System integration'],
      ['Ask about automation', 'Automation and AI'], ['Ask about system care', 'System care']
    ], { rows: [] })
  };
})();

/* Puts each isometric scene in its box, and plays it when it comes into view or its tab is opened. */
function mountScenes() {
  'use strict';
  var boxes = Array.prototype.slice.call(document.querySelectorAll('.iso[data-art]'));
  var moving = 'IntersectionObserver' in window && !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  boxes.forEach(function (box) {
    box.innerHTML = (window.arstechScenes || {})[box.getAttribute('data-art')] || '';
    if (moving) box.classList.add('is-waiting');
  });
  if (!moving) return;
  var seen = new IntersectionObserver(function (entries) {
    entries.forEach(function (entry) {
      var box = entry.target;
      var shown = entry.isIntersecting && getComputedStyle(box).visibility !== 'hidden';
      if (shown && entry.intersectionRatio >= 0.25) {
        box.classList.remove('is-waiting');
        box.classList.add('is-playing');
      } else if (!entry.isIntersecting) {
        box.classList.remove('is-playing');
        box.classList.add('is-waiting');
      }
    });
  }, { threshold: [0, 0.25] });
  boxes.forEach(function (box) { seen.observe(box); });
}

window.startArstechFlow = function () {
  'use strict';
  mountScenes();
  var flow = document.querySelector('.flow');
  if (!flow) return;
  var tabs = Array.prototype.slice.call(flow.querySelectorAll('.flow__tab'));
  var panels = Array.prototype.slice.call(flow.querySelectorAll('.flow__panel'));

  function show(index) {
    tabs.forEach(function (tab, i) {
      var on = i === index;
      tab.classList.toggle('is-active', on);
      tab.classList.toggle('is-done', i < index);
      tab.setAttribute('aria-selected', on ? 'true' : 'false');
      tab.tabIndex = on ? 0 : -1;
    });
    panels.forEach(function (panel, i) {
      panel.classList.toggle('is-active', i === index);
      // Panels share one place, so the scene of the opened stage starts over here
      var scene = panel.querySelector('.iso');
      if (scene && scene.firstChild && flow.classList.contains('is-live')) {
        scene.classList.remove('is-playing');
        if (i === index) { void scene.offsetWidth; scene.classList.remove('is-waiting'); scene.classList.add('is-playing'); }
      }
    });
  }
  tabs.forEach(function (tab, i) {
    tab.addEventListener('click', function () { show(i); });
    tab.addEventListener('keydown', function (e) {
      var step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
      if (!step) return;
      e.preventDefault();
      var next = (i + step + tabs.length) % tabs.length;
      show(next);
      tabs[next].focus();
    });
  });
  flow.classList.add('is-live');
  show(0);
};
