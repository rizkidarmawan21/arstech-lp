const { test, expect } = require('@playwright/test');
const { watch, loadEverything, layoutFacts, contrastOf, headerFit } = require('./support.cjs');

for (const width of [320, 360, 390, 768, 900, 1024, 1366, 1440]) {
  test(`layout and content remain usable at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    const problems = watch(page);
    await page.goto('/');
    await expect(page).toHaveTitle('Business Apps and Websites in Indonesia | Arstech');
    await expect(page.locator('h1')).toContainText('digital partner');
    for (const id of ['services', 'flow', 'work', 'about', 'contact']) {
      await page.locator(`#${id}`).scrollIntoViewIfNeeded();
      await expect(page.locator(`#${id} h2`).first()).toBeVisible();
    }
    await loadEverything(page);
    const layout = await layoutFacts(page);
    expect(layout.scrollWidth).toBeLessThanOrEqual(layout.width);
    expect(layout.unresolved).toBe(false);
    expect(layout.brokenImages).toEqual([]);
    // One row: the header keeps its fixed height, nothing wraps into a second line.
    const headerH = parseFloat(await page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue('--header-h')));
    expect((await page.locator('.header').boundingBox()).height).toBeLessThanOrEqual(headerH + 1);
    expect(problems).toEqual([]);
    await expect(page.locator('.footer__top')).toHaveAttribute('href', '#top');
  });
}

test('the form starts on Not sure yet and the mail draft carries it', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 900 });
  await page.goto('/');
  await expect(page.locator('#cf-type')).toHaveValue('Not sure yet');
  await page.locator('#cf-name').fill('Test visitor');
  await page.locator('#cf-email').fill('visitor@example.com');
  await page.locator('#cf-message').fill('We want to talk about our stock.');
  await page.locator('#cf-consent').check();
  await page.locator('#cf-submit').click();
  await expect(page.locator('#cf-status')).toContainText('Your brief is ready to send');
  const url = new URL(await page.locator('#cf-status a').getAttribute('href'));
  expect(url.searchParams.get('subject')).toBe('Project enquiry: Not sure yet');
  expect(url.searchParams.get('body')).toContain('Project type: Not sure yet');
});

for (const width of [390, 1440]) {
  test(`the offer line is readable under the hero and above the form at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.clock.setFixedTime('2027-01-15T12:00:00+07:00');
    await page.goto('/');
    await expect(page.locator('.hero .promo')).toHaveText('Free until 31 January 2027: consultation, solution design, and a clickable prototype.');
    for (const selector of ['.hero .promo', '#contact .promo']) {
      const { ratio } = await contrastOf(page, selector);
      expect(ratio, selector).toBeGreaterThanOrEqual(4.5);
    }
  });
}

test('the English menu: Articles (ID) in the header, Articles (in Indonesian) in the footer and the phone menu', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/');
  await expect(page.locator('.header .nav-link[href="blog/"]')).toHaveText('Articles (ID)');
  await expect(page.locator('.footer a[href="blog/"]')).toHaveText('Articles (in Indonesian)');
  await page.setViewportSize({ width: 390, height: 844 });
  await page.locator('#menu-toggle').click();
  await expect(page.locator('.mobile-menu__link[href="blog/"]')).toHaveText('Articles (in Indonesian)');
});

test('the redesigned home has no testimonials, WhatsApp contact or placeholders', async ({ page }) => {
  await page.goto('/');
  await expect(page.locator('#voices')).toHaveCount(0);
  await expect(page.locator('a[href*="wa.me"], a[href*="whatsapp" i]')).toHaveCount(0);
  await expect(page.locator('.contact__direct')).not.toContainText('WhatsApp');
  await expect(page.locator('body')).not.toContainText('Client quote');
  expect(await page.locator('main').innerText()).not.toContain('[');
});

test('service exploration updates the preview and the project brief', async ({ page }) => {
  await page.goto('/');
  const websites = page.locator('#cap-trigger-2');
  await websites.click();
  await expect(websites).toHaveAttribute('aria-expanded', 'true');
  await expect(page.locator('#cap-trigger-1')).toHaveAttribute('aria-expanded', 'true');
  await expect(page.locator('.build-preview')).toHaveAttribute('data-preview', '2');
  await expect(page.locator('.build-preview .iso[data-ill="2"]')).toBeVisible();
  await expect(page.locator('#preview-cta')).toContainText('Ask about websites');
  await page.locator('#preview-cta').click();
  await expect(page.locator('#cf-type')).toHaveValue('Websites');
  await page.locator('#cf-submit').click();
  await expect(page.locator('#cf-name')).toBeFocused();
  await expect(page.locator('#cf-name')).toHaveAttribute('aria-invalid', 'true');
  await page.locator('#cf-name').fill('Test visitor');
  await page.locator('#cf-email').fill('visitor@example.com');
  await page.locator('#cf-message').fill('We need a website for our catalogue.');
  await page.locator('#cf-consent').check();
  await page.locator('#cf-submit').click();
  await expect(page.locator('#cf-status')).toContainText('Your brief is ready to send');
  const draft = await page.locator('#cf-status a').getAttribute('href');
  const url = new URL(draft);
  expect(url.protocol).toBe('mailto:');
  expect(url.pathname).toBe('info@arstech.my.id');
  expect(url.searchParams.get('body')).toContain('Project type: Websites');
  expect(url.searchParams.get('body')).toContain('We need a website for our catalogue.');
});

for (const width of [390, 1440]) {
  test(`the preview link carries the default service without choosing one first at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto('/');
    // On wide screens a scroll to the link can switch the preview first, so the click is dispatched in place.
    await expect(page.locator('.build-preview')).toHaveAttribute('data-preview', '1');
    await page.locator('#preview-cta').dispatchEvent('click');
    await expect(page.locator('#cf-type')).toHaveValue('Business apps');
    await page.locator('#cf-name').fill('Test visitor');
    await page.locator('#cf-email').fill('visitor@example.com');
    await page.locator('#cf-message').fill('We need an app for our stock and billing.');
    await page.locator('#cf-consent').check();
    await page.locator('#cf-submit').click();
    await expect(page.locator('#cf-status')).toContainText('Your brief is ready to send');
    const url = new URL(await page.locator('#cf-status a').getAttribute('href'));
    expect(url.searchParams.get('subject')).toBe('Project enquiry: Business apps');
    expect(url.searchParams.get('body')).toContain('Project type: Business apps');
  });
}

test('each service has its own illustration and fits its box', async ({ page }) => {
  for (const width of [390, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto('/');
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
  await page.goto('/');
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

test('the work link opens the work page, the switch goes to Indonesian', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/');
  await page.locator('.header .nav-link[href="work/"]').click();
  await expect(page).toHaveURL(/\/work\/$/);
  await expect(page.locator('.lang-switch--header a[hreflang="id"]')).toHaveAttribute('href', '../id/karya/');
  await page.locator('.lang-switch--header a[hreflang="id"]').click();
  await expect(page).toHaveURL(/\/id\/karya\/$/);
});

test('the hero ASCII orbit has an accessible description and renders', async ({ page }) => {
  await page.goto('/');
  const orbit = page.getByRole('img', { name: /rotating three-dimensional shape/ });
  await expect(orbit).toBeVisible();
  await expect(orbit).toHaveClass(/is-rendered/);
  await expect(page.locator('[data-ascii-art] canvas')).toHaveCount(1);
  await expect(page.locator('.ascii-art__fallback').first()).toBeHidden();
});

test('the ASCII orbit animates and pauses outside the viewport', async ({ page }) => {
  await page.goto('/');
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

test('reduced motion and JavaScript-disabled fallbacks keep content accessible', async ({ browser }) => {
  const reduced = await browser.newContext({ reducedMotion: 'reduce' });
  const page = await reduced.newPage();
  await page.goto('http://127.0.0.1:4173/');
  await expect(page.locator('.ascii-art--hero')).toHaveClass(/is-rendered/);
  const animations = await page.evaluate(() => document.getAnimations().filter(a => a.playState === 'running').length);
  expect(animations).toBe(0);
  await reduced.close();
  const noJs = await browser.newContext({ javaScriptEnabled: false, viewport: { width: 390, height: 844 } });
  const fallback = await noJs.newPage();
  await fallback.goto('http://127.0.0.1:4173/');
  await expect(fallback.locator('h1')).toBeVisible();
  await expect(fallback.locator('#cap-panel-1')).toBeVisible();
  await expect(fallback.locator('.ascii-art--hero .ascii-art__fallback')).toBeVisible();
  await expect(fallback.locator('.ascii-art--hero .ascii-art__fallback')).toContainText(/[#%*]/);
  await expect(fallback.locator('a[href="mailto:info@arstech.my.id"]').first()).toBeVisible();
  await noJs.close();
});

test('skip link moves focus into the section it skips to', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/');
  await page.keyboard.press('Tab');
  await expect(page.locator('.skip-link')).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/#main$/);
  await expect(page.locator('#main')).toBeFocused();
});

test('section links keep the browser behaviour for modified and non-primary clicks', async ({ page }) => {
  await page.goto('/');
  const prevented = await page.locator('a[href="#services"]').first().evaluate(el => {
    const click = init => {
      const event = new MouseEvent('click', { bubbles: true, cancelable: true, button: 0, ...init });
      el.dispatchEvent(event);
      return event.defaultPrevented;
    };
    return [click({}), click({ ctrlKey: true }), click({ metaKey: true }), click({ shiftKey: true }), click({ altKey: true }), click({ button: 1 })];
  });
  expect(prevented).toEqual([true, false, false, false, false, false]);
});

test('sticky service preview follows the scroll and the services stay selectable', async ({ page }) => {
  for (const viewport of [{ width: 1024, height: 768 }, { width: 1440, height: 900 }]) {
    await page.setViewportSize(viewport);
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await page.goto('/');
    const preview = page.locator('.build-preview');
    const head = page.locator('.capabilities-layout__head');
    for (const id of [1, 2, 3, 4, 5, 3, 2, 1]) {
      await page.evaluate(id => {
        const header = document.querySelector('.header').getBoundingClientRect().bottom;
        const target = document.querySelector(`#cap-trigger-${id}`).getBoundingClientRect().top + scrollY;
        window.scrollTo({ top: target - header - 16, behavior: 'instant' });
      }, id);
      await expect(page.locator(`#cap-trigger-${id}`)).toHaveAttribute('aria-expanded', 'true');
      await expect(preview).toHaveAttribute('data-preview', String(id));
      await expect(page.locator('.capability.is-open')).toHaveCount(id);
      await expect(page.locator('.capability.is-current')).toHaveCount(1);
      const box = await head.boundingBox();
      expect(box.y + box.height).toBeLessThan(viewport.height);
    }
    const firstHeight = await page.locator('.capability').first().evaluate(el => el.getBoundingClientRect().height);
    await page.mouse.wheel(0, firstHeight);
    await expect(preview).toHaveAttribute('data-preview', '2');
    await page.mouse.wheel(0, -firstHeight);
    await expect(preview).toHaveAttribute('data-preview', '1');
  }
});

test('mobile preview stays compact and services remain manually selectable', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/');
  await page.locator('#cap-trigger-2').click();
  await expect(page.locator('.build-preview')).toHaveAttribute('data-preview', '2');
  const box = await page.locator('.capabilities-layout__head').boundingBox();
  expect(box.height).toBeLessThan(640);
  await page.locator('#cap-trigger-4').scrollIntoViewIfNeeded();
  await expect(page.locator('.build-preview')).toHaveAttribute('data-preview', '2');
  await page.locator('#cap-trigger-4').click();
  await expect(page.locator('.build-preview')).toHaveAttribute('data-preview', '4');
});

test('without JavaScript the contact forms are hidden and name the mail address', async ({ browser }) => {
  const context = await browser.newContext({ javaScriptEnabled: false, viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();
  for (const path of ['/', '/id/']) {
    await page.goto(path);
    await expect(page.locator('#contact-form')).toBeHidden();
    await expect(page.locator('#cf-submit')).toBeHidden();
    await expect(page.locator('.contact > noscript a[href="mailto:info@arstech.my.id"]')).toBeVisible();
  }
  await context.close();
});

test('without JavaScript the working method stages stack one above another', async ({ browser }) => {
  const context = await browser.newContext({ javaScriptEnabled: false });
  const page = await context.newPage();
  for (const width of [390, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    for (const path of ['/', '/id/']) {
      await page.goto(path);
      const panels = page.locator('.flow__panel');
      await expect(panels).toHaveCount(4);
      const boxes = await panels.evaluateAll(list => list.map(panel => panel.getBoundingClientRect().toJSON()));
      for (let i = 1; i < boxes.length; i++) {
        expect(boxes[i].top, `${path} at ${width}px: panel ${i + 1} starts above panel ${i}`).toBeGreaterThanOrEqual(boxes[i - 1].bottom - 0.5);
      }
      for (const panel of await panels.all()) await expect(panel).toBeVisible();
    }
  }
  await context.close();
});

test('language switch: desktop and mobile point to the Indonesian home, English is current', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/');
  await expect(page.locator('.lang-switch--header [lang="en"][aria-current="true"]')).toBeVisible();
  await expect(page.locator('.lang-switch--header a[hreflang="id"]')).toHaveAttribute('href', 'id/');
  await page.setViewportSize({ width: 390, height: 844 });
  await page.locator('#menu-toggle').click();
  await expect(page.locator('.lang-switch--menu a[hreflang="id"]')).toHaveAttribute('href', 'id/');
  await expect(page.locator('.lang-switch--menu a[hreflang="id"]')).toBeVisible();
});

test('English home carries its canonical and the hreflang alternates', async ({ page }) => {
  await page.goto('/');
  await expect(page.locator('link[rel="canonical"]')).toHaveAttribute('href', 'https://arstech.my.id/');
  await expect(page.locator('link[hreflang="en"]')).toHaveAttribute('href', 'https://arstech.my.id/');
  await expect(page.locator('link[hreflang="id"]')).toHaveAttribute('href', 'https://arstech.my.id/id/');
  await expect(page.locator('link[hreflang="x-default"]')).toHaveAttribute('href', 'https://arstech.my.id/');
  await expect(page.locator('meta[property="og:image"]')).toHaveAttribute('content', /og-card\.png\?v=/);
});

for (const width of [900, 920, 940]) {
  test(`the English header fits at ${width}px: one line per link and button, button inside the container`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto('/');
    const fit = await headerFit(page);
    expect(fit.navLines).toEqual(Array(5).fill(1));
    expect(fit.ctaLines).toBe(1);
    expect(fit.ctaRight).toBeLessThanOrEqual(fit.contentRight + 0.5);
    expect(fit.ctaHeight).toBeLessThanOrEqual(44.5);
    expect(fit.navRight).toBeLessThanOrEqual(fit.actionsLeft);
  });
}
