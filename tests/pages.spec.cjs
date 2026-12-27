const { test, expect } = require('@playwright/test');
const { watch, loadEverything, layoutFacts, headerFit } = require('./support.cjs');

const PAGES = [
  { path: '/work/', h1: 'Our work', projects: 7 },
  { path: '/id/karya/', h1: 'Karya kami', projects: 7 },
  { path: '/blog/', h1: null, cards: 5 },
  { path: '/blog/otomasi-proses-bisnis-dengan-ai/', h1: null },
];

for (const width of [360, 390, 768, 1366, 1440]) {
  for (const entry of PAGES) {
    test(`${entry.path} has no sideways scroll, errors or failed requests at ${width}px`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      const problems = watch(page);
      await page.goto(entry.path);
      await expect(page.locator('h1')).toHaveCount(1);
      await loadEverything(page);
      const layout = await layoutFacts(page);
      expect(layout.scrollWidth).toBeLessThanOrEqual(layout.width);
      expect(layout.unresolved).toBe(false);
      expect(layout.brokenImages).toEqual([]);
      expect(problems).toEqual([]);
    });
  }
}

test('work pages list the seven projects, with one visit link and no picture for Jurnalin', async ({ page }) => {
  for (const entry of PAGES.filter(p => p.projects)) {
    await page.goto(entry.path);
    await expect(page.locator('article.work')).toHaveCount(entry.projects);
    await expect(page.locator('article.work h2', { hasText: 'Jurnalin' })).toHaveCount(1);
    await expect(page.locator('article.work').filter({ hasText: 'Jurnalin' }).locator('img')).toHaveCount(0);
    await expect(page.locator('article.work').filter({ hasText: 'PrismBilling' }).locator('a')).toHaveCount(0);
    await expect(page.locator('a[href*="tap.arstech.my.id"]')).toHaveCount(1);
  }
});

test('work page header and CTA link to the home page sections', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/work/');
  await expect(page.locator('.nav-link.is-active')).toHaveText('Work');
  await page.locator('.header .nav-link', { hasText: 'Services' }).click();
  await expect(page).toHaveURL(/\/#services$/);
  await expect(page.locator('#services')).toBeInViewport();
  await page.goto('/work/');
  await page.locator('.page-cta a.btn').click();
  await expect(page).toHaveURL(/\/#contact$/);
  await expect(page.locator('#contact')).toBeInViewport();
});

test('work page switches to the Indonesian work page and back', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/work/');
  await page.locator('.lang-switch--header a[hreflang="id"]').click();
  await expect(page).toHaveURL(/\/id\/karya\/$/);
  await expect(page.locator('html')).toHaveAttribute('lang', 'id');
  await expect(page.locator('.lang-switch--header a[hreflang="en"]')).toHaveAttribute('href', '../../work/');
  await page.locator('.lang-switch--header a[hreflang="en"]').click();
  await expect(page).toHaveURL(/\/work\/$/);
});

test('mobile menu on a work page opens and closes', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/id/karya/');
  const toggle = page.locator('#menu-toggle');
  await toggle.click();
  await expect(toggle).toHaveAttribute('aria-expanded', 'true');
  await expect(page.locator('.mobile-menu__link', { hasText: 'Karya' })).toHaveAttribute('href', '../../id/karya/');
  await page.keyboard.press('Escape');
  await expect(toggle).toHaveAttribute('aria-expanded', 'false');
});

test('blog list shows the five live articles and the article links back home', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/blog/');
  await expect(page.locator('.article-card')).toHaveCount(5);
  await expect(page.locator('.nav-link.is-active')).toHaveText('Artikel');
  await page.goto('/blog/otomasi-proses-bisnis-dengan-ai/');
  await expect(page.locator('.lang-switch--header a[hreflang="en"]')).toHaveAttribute('href', '../../');
  await expect(page.locator('.footer__top')).toHaveAttribute('href', '../../id/');
});

for (const path of ['/work/', '/id/karya/', '/404.html']) {
  for (const width of [900, 920, 940]) {
    test(`the header fits at ${width}px on ${path}: one line per link and button, button inside the container`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.goto(path);
      const fit = await headerFit(page);
      expect(fit.navLines.length).toBeGreaterThan(0);
      expect(fit.navLines.every(lines => lines === 1)).toBe(true);
      expect(fit.ctaLines).toBe(1);
      expect(fit.ctaRight).toBeLessThanOrEqual(fit.contentRight + 0.5);
      expect(fit.ctaHeight).toBeLessThanOrEqual(44.5);
      expect(fit.navRight).toBeLessThanOrEqual(fit.actionsLeft);
    });
  }
}
