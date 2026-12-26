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

module.exports = { watch, loadEverything, layoutFacts };
