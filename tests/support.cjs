// Shared helpers for the browser tests. Not a test file: Playwright only runs *.spec.cjs.

// Records what a visitor would notice: uncaught errors, console errors, failed requests and HTTP errors.
function watch(page) {
  const problems = [];
  page.on('pageerror', error => problems.push(`pageerror: ${error.message}`));
  page.on('console', message => {
    if (message.type() === 'error') problems.push(`console: ${message.text()}`);
  });
  page.on('requestfailed', request => problems.push(`requestfailed: ${request.url()}`));
  page.on('response', response => {
    if (response.status() >= 400) problems.push(`${response.status()}: ${response.url()}`);
  });
  return problems;
}

// Scrolls the whole page once and brings every lazy image into view, so the images load before the layout is measured.
async function loadEverything(page) {
  await page.evaluate(async () => {
    for (let y = 0; y < document.body.scrollHeight; y += 400) {
      window.scrollTo(0, y);
      await new Promise(resolve => setTimeout(resolve, 30));
    }
    for (const img of document.images) {
      img.scrollIntoView({ block: 'center' });
      await new Promise(resolve => setTimeout(resolve, 250));
    }
    window.scrollTo(0, 0);
  });
  await page.waitForFunction(() => [...document.images].every(img => img.complete));
}

// Layout facts for one page: no sideways scroll, no leftover placeholders, no image that failed to load.
function layoutFacts(page) {
  return page.evaluate(() => ({
    width: window.innerWidth,
    scrollWidth: document.documentElement.scrollWidth,
    unresolved: document.body.innerHTML.includes('{{'),
    brokenImages: [...document.images]
      .filter(img => img.naturalWidth === 0)
      .map(img => img.getAttribute('src')),
  }));
}

// WCAG contrast of an element's text against the nearest opaque background behind it.
function contrastOf(page, selector) {
  return page.locator(selector).first().evaluate(el => {
    const numbers = css => css.match(/[\d.]+/g).map(Number);
    const luminance = ([r, g, b]) => {
      const [R, G, B] = [r, g, b].map(v => {
        const c = v / 255;
        return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
      });
      return 0.2126 * R + 0.7152 * G + 0.0722 * B;
    };
    let background = 'rgb(255, 255, 255)';
    for (let node = el; node; node = node.parentElement) {
      const color = getComputedStyle(node).backgroundColor;
      const parts = numbers(color);
      if (parts.length === 3 || parts[3] > 0) {
        background = color;
        break;
      }
    }
    const foreground = getComputedStyle(el).color;
    const [a, b] = [luminance(numbers(foreground)), luminance(numbers(background))].sort((x, y) => y - x);
    return { foreground, background, ratio: (a + 0.05) / (b + 0.05) };
  });
}

// Header at the current width: lines per nav link and per button, the button's right edge against the content edge,
// its height, and the nav's right edge against the actions. Only meaningful from 900px, where the nav and button show.
function headerFit(page) {
  return page.evaluate(() => {
    const lines = el => {
      const range = document.createRange();
      range.selectNodeContents(el);
      return new Set([...range.getClientRects()].map(rect => Math.round(rect.top))).size;
    };
    const inner = document.querySelector('.header__inner');
    const cta = document.querySelector('.header__cta');
    return {
      navLines: [...document.querySelectorAll('.nav .nav-link')].map(lines),
      ctaLines: lines(cta),
      ctaRight: cta.getBoundingClientRect().right,
      ctaHeight: cta.getBoundingClientRect().height,
      contentRight: inner.getBoundingClientRect().right - parseFloat(getComputedStyle(inner).paddingRight),
      navRight: document.querySelector('.nav').getBoundingClientRect().right,
      actionsLeft: document.querySelector('.header__actions').getBoundingClientRect().left,
    };
  });
}

module.exports = { watch, loadEverything, layoutFacts, contrastOf, headerFit };
