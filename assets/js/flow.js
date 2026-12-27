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
  if (!moving) return moving;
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
  return moving;
}

window.startArstechFlow = function () {
  'use strict';
  var moving = mountScenes();
  var flow = document.querySelector('.flow');
  if (!flow) return;
  var stages = Array.prototype.slice.call(flow.querySelectorAll('.flow__tab'));
  var panels = Array.prototype.slice.call(flow.querySelectorAll('.flow__panel'));
  var wide = window.matchMedia('(min-width: 900px)');
  var open = stages.map(function () { return false; });
  var last = 0;

  // Laptop keeps one detail open, the last one chosen. Phone lets each stage open and close on its own.
  function render() {
    if (wide.matches) {
      // Laptop shows one detail: the last one chosen if it is still open, else the first one open
      var first = open.indexOf(true);
      if (!open[last] && first !== -1) last = first;
      open = open.map(function (_, i) { return i === last; });
    }
    stages.forEach(function (stage, i) {
      var was = stage.getAttribute('aria-expanded') === 'true';
      stage.setAttribute('aria-expanded', open[i] ? 'true' : 'false');
      // Laptop: the open stage is the blue box, so it is not a button to press again
      if (wide.matches && open[i]) stage.setAttribute('aria-disabled', 'true');
      else stage.removeAttribute('aria-disabled');
      panels[i].classList.toggle('is-open', open[i]);
      // A detail that opens starts its scene over, the same as the first time it shows
      var scene = panels[i].querySelector('.iso');
      if (open[i] && !was && scene && scene.firstChild) {
        scene.classList.remove('is-playing');
        // Phone: the detail may open below the screen, so the observer plays the scene once it is in view
        if (moving && !wide.matches) {
          scene.classList.add('is-waiting');
        } else {
          void scene.offsetWidth;
          scene.classList.remove('is-waiting');
          scene.classList.add('is-playing');
        }
      }
    });
  }

  function choose(index) {
    if (wide.matches) {
      if (index === last && open[index]) return;
      last = index;
      open = open.map(function () { return false; });
      open[index] = true;
    } else {
      open[index] = !open[index];
      if (open[index]) last = index;
    }
    render();
  }

  stages.forEach(function (stage, i) {
    stage.addEventListener('click', function () { choose(i); });
  });
  if (wide.addEventListener) wide.addEventListener('change', render);
  flow.classList.add('is-live');
  open[0] = true;
  render();
};
