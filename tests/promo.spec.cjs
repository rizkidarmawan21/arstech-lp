const { test, expect } = require('@playwright/test');

// The offer line ends at 2027-02-01T00:00:00+07:00 (PROMO_END in build.py). The browser hides it from that instant,
// whatever the device's time zone, and the build leaves it out from that day on.
const BEFORE = '2027-01-31T23:59:59+07:00';
const END = '2027-02-01T00:00:00+07:00';

const PAGES = [
  {
    path: '/',
    lines: {
      '.hero .promo': 'Free until 31 January 2027: consultation, solution design, and a clickable prototype.',
      '#contact .promo': 'Free until 31 January 2027: consultation, solution design, and a clickable prototype.',
    },
  },
  {
    path: '/id/',
    lines: {
      '.hero .promo': 'Gratis sampai 31 Januari 2027: konsultasi, rancangan solusi, dan prototipe yang dapat diklik.',
      '#contact .promo': 'Gratis sampai 31 Januari 2027: konsultasi, rancangan solusi, dan prototipe yang dapat diklik.',
    },
  },
];

for (const timezoneId of ['Asia/Jakarta', 'America/New_York', 'Asia/Tokyo']) {
  test.describe(`offer line end with the device in ${timezoneId}`, () => {
    test.use({ timezoneId, viewport: { width: 1440, height: 900 } });

    for (const { path, lines } of PAGES) {
      test(`${path} shows both lines one second before the end`, async ({ page }) => {
        await page.clock.setFixedTime(BEFORE);
        await page.goto(path);
        expect(await page.evaluate(() => document.documentElement.classList.contains('promo-over'))).toBe(false);
        for (const [selector, text] of Object.entries(lines)) {
          await expect(page.locator(selector)).toHaveText(text);
          await expect(page.locator(selector)).toBeVisible();
        }
      });

      test(`${path} hides both lines from the end, with no gap left`, async ({ page }) => {
        await page.clock.setFixedTime(END);
        await page.goto(path);
        expect(await page.evaluate(() => document.documentElement.classList.contains('promo-over'))).toBe(true);
        for (const selector of Object.keys(lines)) {
          await expect(page.locator(selector)).toBeHidden();
          expect(await page.locator(selector).evaluate(el => getComputedStyle(el).display), selector).toBe('none');
        }
      });
    }
  });
}
