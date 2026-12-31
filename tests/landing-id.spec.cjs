const { test, expect } = require('@playwright/test');
const { watch, loadEverything, layoutFacts, contrastOf, headerFit } = require('./support.cjs');

for (const width of [360, 390, 768, 1366, 1440]) {
  test(`layout and content remain usable at ${width}px on /id/`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    const problems = watch(page);
    await page.goto('/id/');
    await expect(page).toHaveTitle('Pembuatan Aplikasi dan Website untuk UMKM | Arstech');
    await expect(page.locator('h1')).toContainText('Partner digital');
    for (const id of ['services', 'flow', 'work', 'about', 'contact']) {
      await page.locator(`#${id}`).scrollIntoViewIfNeeded();
      await expect(page.locator(`#${id} h2`).first()).toBeVisible();
    }
    await loadEverything(page);
    const layout = await layoutFacts(page);
    expect(layout.scrollWidth).toBeLessThanOrEqual(layout.width);
    expect(layout.unresolved).toBe(false);
    expect(layout.brokenImages).toEqual([]);
    const headerH = parseFloat(await page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue('--header-h')));
    expect((await page.locator('.header').boundingBox()).height).toBeLessThanOrEqual(headerH + 1);
    expect(problems).toEqual([]);
    await expect(page.locator('.footer__top')).toHaveAttribute('href', '#top');
  });
}

test('the redesigned Indonesian home has no testimonials, WhatsApp contact or placeholders', async ({ page }) => {
  await page.goto('/id/');
  await expect(page.locator('#voices')).toHaveCount(0);
  await expect(page.locator('a[href*="wa.me"], a[href*="whatsapp" i]')).toHaveCount(0);
  await expect(page.locator('.contact__direct')).not.toContainText('WhatsApp');
  await expect(page.locator('body')).not.toContainText('Kutipan klien');
  expect(await page.locator('main').innerText()).not.toContain('[');
});

test('service exploration updates the preview and the project brief in Indonesian', async ({ page }) => {
  await page.goto('/id/');
  const websites = page.locator('#cap-trigger-2');
  await websites.click();
  await expect(websites).toHaveAttribute('aria-expanded', 'true');
  await expect(page.locator('.build-preview')).toHaveAttribute('data-preview', '2');
  await expect(page.locator('.build-preview .iso[data-ill="2"]')).toBeVisible();
  await expect(page.locator('#preview-cta')).toContainText('Konsultasikan website');
  await page.locator('#preview-cta').click();
  await expect(page.locator('#cf-type')).toHaveValue('Website');
  await page.locator('#cf-submit').click();
  await expect(page.locator('#cf-name')).toBeFocused();
  await expect(page.locator('#cf-name')).toHaveAttribute('aria-invalid', 'true');
  await page.locator('#cf-name').fill('Pengunjung Uji');
  await page.locator('#cf-email').fill('pengunjung@example.com');
  await page.locator('#cf-message').fill('Kami butuh katalog produk online.');
  await page.locator('#cf-consent').check();
  await page.locator('#cf-submit').click();
  await expect(page.locator('#cf-status')).toContainText('Email Anda siap dikirim');
  const draft = await page.locator('#cf-status a').getAttribute('href');
  const url = new URL(draft);
  expect(url.protocol).toBe('mailto:');
  expect(url.pathname).toBe('info@arstech.my.id');
  expect(url.searchParams.get('body')).toContain('Jenis proyek: Website');
  expect(url.searchParams.get('body')).toContain('Kami butuh katalog produk online.');
});

test('the form starts on Belum tahu and the mail draft carries it', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 900 });
  await page.goto('/id/');
  await expect(page.locator('#cf-type')).toHaveValue('Belum tahu');
  await page.locator('#cf-name').fill('Pengunjung Uji');
  await page.locator('#cf-email').fill('pengunjung@example.com');
  await page.locator('#cf-message').fill('Kami ingin bicara soal stok.');
  await page.locator('#cf-consent').check();
  await page.locator('#cf-submit').click();
  await expect(page.locator('#cf-status')).toContainText('Email Anda siap dikirim');
  const url = new URL(await page.locator('#cf-status a').getAttribute('href'));
  expect(url.searchParams.get('subject')).toBe('Pertanyaan proyek: Belum tahu');
  expect(url.searchParams.get('body')).toContain('Jenis proyek: Belum tahu');
});

for (const width of [390, 1440]) {
  test(`the offer line is readable under the hero and above the form on /id/ at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.clock.setFixedTime('2027-01-15T12:00:00+07:00');
    await page.goto('/id/');
    await expect(page.locator('.hero .promo')).toHaveText('Gratis sampai 31 Januari 2027: konsultasi, rancangan solusi, dan prototipe yang dapat diklik.');
    for (const selector of ['.hero .promo', '#contact .promo']) {
      const { ratio } = await contrastOf(page, selector);
      expect(ratio, selector).toBeGreaterThanOrEqual(4.5);
    }
  });
}

for (const width of [390, 1440]) {
  test(`the preview link carries the default service without choosing one first on /id/ at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto('/id/');
    // On wide screens a scroll to the link can switch the preview first, so the click is dispatched in place.
    await expect(page.locator('.build-preview')).toHaveAttribute('data-preview', '1');
    await page.locator('#preview-cta').dispatchEvent('click');
    await expect(page.locator('#cf-type')).toHaveValue('Aplikasi bisnis');
    await page.locator('#cf-name').fill('Pengunjung Uji');
    await page.locator('#cf-email').fill('pengunjung@example.com');
    await page.locator('#cf-message').fill('Kami butuh aplikasi untuk stok dan penagihan.');
    await page.locator('#cf-consent').check();
    await page.locator('#cf-submit').click();
    await expect(page.locator('#cf-status')).toContainText('Email Anda siap dikirim');
    const url = new URL(await page.locator('#cf-status a').getAttribute('href'));
    expect(url.searchParams.get('subject')).toBe('Pertanyaan proyek: Aplikasi bisnis');
    expect(url.searchParams.get('body')).toContain('Jenis proyek: Aplikasi bisnis');
  });
}

test('each service has its own illustration and fits its box', async ({ page }) => {
  for (const width of [390, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto('/id/');
    for (let index = 1; index <= 5; index++) {
      await page.locator(`#cap-trigger-${index}`).click();
      await expect(page.locator('.build-preview')).toHaveAttribute('data-preview', String(index));
      const scene = page.locator(`.build-preview .iso[data-ill="${index}"]`);
      await expect(scene).toBeVisible();
      await expect(scene.locator('svg')).toHaveCount(1);
      const box = await scene.boundingBox();
      expect(box.x + box.width).toBeLessThanOrEqual(width + 1);
    }
  }
});

test('the mobile menu supports focus containment and Escape', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/id/');
  const toggle = page.locator('#menu-toggle');
  await toggle.click();
  await expect(toggle).toHaveAttribute('aria-expanded', 'true');
  await expect(page.locator('.mobile-menu__link').first()).toBeFocused();
  await page.locator('.mobile-menu__cta').focus();
  await page.keyboard.press('Tab');
  await expect(toggle).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(toggle).toHaveAttribute('aria-expanded', 'false');
  await expect(toggle).toBeFocused();
  await toggle.click();
  await page.locator('.mobile-menu__link').first().click();
  await expect(toggle).toHaveAttribute('aria-expanded', 'false');
  await expect(page).toHaveURL(/#services$/);
});

test('the Karya link opens the Indonesian work page, the switch goes to English', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/id/');
  await page.locator('.header .nav-link[href$="id/karya/"]').click();
  await expect(page).toHaveURL(/\/id\/karya\/$/);
  await expect(page.locator('.lang-switch--header a[hreflang="en"]')).toHaveAttribute('href', '../../work/');
  await page.locator('.lang-switch--header a[hreflang="en"]').click();
  await expect(page).toHaveURL(/\/work\/$/);
});

test('the hero ASCII orbit has an accessible description in Indonesian and renders', async ({ page }) => {
  await page.goto('/id/');
  const orbit = page.getByRole('img', { name: /Bentuk tiga dimensi berputar/ });
  await expect(orbit).toBeVisible();
  await expect(orbit).toHaveClass(/is-rendered/);
  await expect(page.locator('[data-ascii-art] canvas')).toHaveCount(1);
  await expect(page.locator('.ascii-art__fallback').first()).toBeHidden();
});

test('the ASCII orbit animates and pauses outside the viewport', async ({ page }) => {
  await page.goto('/id/');
  const canvas = page.locator('.ascii-art--hero canvas');
  await expect(page.locator('.ascii-art--hero')).toHaveClass(/is-rendered/);
  const first = await canvas.evaluate(el => el.toDataURL());
  await expect.poll(() => canvas.evaluate(el => el.toDataURL())).not.toBe(first);
  await page.locator('#contact').scrollIntoViewIfNeeded();
  await page.waitForTimeout(250);
  const paused = await canvas.evaluate(el => el.toDataURL());
  await page.waitForTimeout(400);
  expect(await canvas.evaluate(el => el.toDataURL())).toBe(paused);
  await page.locator('#top').scrollIntoViewIfNeeded();
  await expect.poll(() => canvas.evaluate(el => el.toDataURL())).not.toBe(paused);
  await page.emulateMedia({ reducedMotion: 'reduce' });
  const reduced = await canvas.evaluate(el => el.toDataURL());
  await page.waitForTimeout(400);
  expect(await canvas.evaluate(el => el.toDataURL())).toBe(reduced);
});

test('reduced motion and JavaScript-disabled fallbacks keep /id/ accessible', async ({ browser }) => {
  const reduced = await browser.newContext({ reducedMotion: 'reduce' });
  const page = await reduced.newPage();
  await page.goto('http://127.0.0.1:4173/id/');
  await expect(page.locator('.ascii-art--hero')).toHaveClass(/is-rendered/);
  const animations = await page.evaluate(() => document.getAnimations().filter(a => a.playState === 'running').length);
  expect(animations).toBe(0);
  await reduced.close();
  const noJs = await browser.newContext({ javaScriptEnabled: false, viewport: { width: 390, height: 844 } });
  const fallback = await noJs.newPage();
  await fallback.goto('http://127.0.0.1:4173/id/');
  await expect(fallback.locator('h1')).toBeVisible();
  await expect(fallback.locator('#cap-panel-1')).toBeVisible();
  await expect(fallback.locator('.ascii-art--hero .ascii-art__fallback')).toBeVisible();
  await expect(fallback.locator('.ascii-art--hero .ascii-art__fallback')).toContainText(/[#%*]/);
  await expect(fallback.locator('a[href="mailto:info@arstech.my.id"]').first()).toBeVisible();
  await noJs.close();
});

test('language switch: desktop and mobile point to the English home, Indonesian is current', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/id/');
  await expect(page.locator('.lang-switch--header [lang="id"][aria-current="true"]')).toBeVisible();
  await expect(page.locator('.lang-switch--header a[hreflang="en"]')).toHaveAttribute('href', '../');
  await page.setViewportSize({ width: 390, height: 844 });
  await page.locator('#menu-toggle').click();
  await expect(page.locator('.lang-switch--menu a[hreflang="en"]')).toHaveAttribute('href', '../');
  await expect(page.locator('.lang-switch--menu a[hreflang="en"]')).toBeVisible();
});

test('Indonesian home carries its canonical, the alternates and /id/ links', async ({ page }) => {
  await page.goto('/id/');
  await expect(page.locator('html')).toHaveAttribute('lang', 'id');
  await expect(page.locator('link[rel="canonical"]')).toHaveAttribute('href', 'https://arstech.my.id/id/');
  await expect(page.locator('link[hreflang="en"]')).toHaveAttribute('href', 'https://arstech.my.id/');
  await expect(page.locator('link[hreflang="id"]')).toHaveAttribute('href', 'https://arstech.my.id/id/');
  await expect(page.locator('.header__cta')).toHaveAttribute('href', '#contact');
  await expect(page.locator('.footer__nav a[href="#contact"]')).toHaveCount(1);
});

for (const width of [900, 920, 940]) {
  test(`the Indonesian header fits at ${width}px: one line per link and button, button inside the container`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto('/id/');
    const fit = await headerFit(page);
    expect(fit.navLines).toEqual(Array(5).fill(1));
    expect(fit.ctaLines).toBe(1);
    expect(fit.ctaRight).toBeLessThanOrEqual(fit.contentRight + 0.5);
    expect(fit.ctaHeight).toBeLessThanOrEqual(44.5);
    expect(fit.navRight).toBeLessThanOrEqual(fit.actionsLeft);
  });
}
