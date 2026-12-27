const { test, expect } = require('@playwright/test');
const { watch } = require('./support.cjs');

// The four working-method stages, on the English and the Indonesian home page.
// Phone (390px): each stage is a row, its detail opens right under it. Laptop (1440px): four boxes, one detail open.
const HOMES = [
  ['/', 'English'],
  ['/id/', 'Indonesian'],
];
const PHONE = { width: 390, height: 844 };
const LAPTOP = { width: 1440, height: 900 };
const BLUE = 'rgb(0, 104, 222)';
const BLUE_TINT = 'rgb(234, 243, 255)';

function boxStyle(locator) {
  return locator.evaluate(el => {
    const style = getComputedStyle(el);
    return {
      background: style.backgroundColor,
      border: style.borderTopColor,
      sign: getComputedStyle(el.querySelector('.flow__sign')).display,
    };
  });
}

for (const [path, language] of HOMES) {
  test.describe(`${language} home: working method stages`, () => {
    test('the first stage is open at load, the others are closed', async ({ page }) => {
      await page.setViewportSize(PHONE);
      await page.goto(path);
      await expect(page.locator('#flow-tab-1')).toHaveAttribute('aria-expanded', 'true');
      await expect(page.locator('#flow-panel-1')).toBeVisible();
      for (const n of [2, 3, 4]) {
        await expect(page.locator(`#flow-tab-${n}`)).toHaveAttribute('aria-expanded', 'false');
        await expect(page.locator(`#flow-panel-${n}`)).toBeHidden();
      }
    });

    test('phone: a tap opens the detail directly under its stage, the page does not jump, a second tap closes it', async ({ page }) => {
      await page.setViewportSize(PHONE);
      await page.goto(path);
      const tab = page.locator('#flow-tab-3');
      const panel = page.locator('#flow-panel-3');
      await tab.scrollIntoViewIfNeeded();
      const before = await tab.boundingBox();
      await tab.click();
      await expect(tab).toHaveAttribute('aria-expanded', 'true');
      await expect(panel).toBeVisible();
      // The detail slides in for 380ms: measure it once the slide has ended
      await panel.evaluate(el => Promise.all(el.getAnimations().map(animation => animation.finished)));
      const button = await tab.boundingBox();
      const detail = await panel.boundingBox();
      const next = await page.locator('#flow-tab-4').boundingBox();
      expect(Math.abs(detail.y - (button.y + button.height)), `${path}: detail starts under stage 3`).toBeLessThanOrEqual(1);
      expect(detail.y + detail.height, `${path}: detail ends above stage 4`).toBeLessThanOrEqual(next.y + 1);
      expect(Math.abs(button.y - before.y), `${path}: stage 3 did not move when it opened`).toBeLessThanOrEqual(1);
      expect(button.height, `${path}: stage 3 is at least 44px high`).toBeGreaterThanOrEqual(44);
      await tab.click();
      await expect(tab).toHaveAttribute('aria-expanded', 'false');
      await expect(panel).toBeHidden();
    });

    test('phone: more than one detail can be open at once', async ({ page }) => {
      await page.setViewportSize(PHONE);
      await page.goto(path);
      await page.locator('#flow-tab-2').click();
      await expect(page.locator('#flow-tab-1')).toHaveAttribute('aria-expanded', 'true');
      await expect(page.locator('#flow-tab-2')).toHaveAttribute('aria-expanded', 'true');
      await expect(page.locator('#flow-panel-1')).toBeVisible();
      await expect(page.locator('#flow-panel-2')).toBeVisible();
    });

    test('laptop: the open stage is a blue box, the others are plain boxes, one detail under the row', async ({ page }) => {
      await page.setViewportSize(LAPTOP);
      await page.goto(path);
      const first = page.locator('#flow-tab-1');
      const second = page.locator('#flow-tab-2');
      await expect(first).toHaveAttribute('aria-expanded', 'true');
      expect(await boxStyle(first)).toEqual({ background: BLUE_TINT, border: BLUE, sign: 'none' });
      await second.click();
      await expect(second).toHaveAttribute('aria-expanded', 'true');
      await expect(first).toHaveAttribute('aria-expanded', 'false');
      await expect(page.locator('#flow-panel-1')).toBeHidden();
      await expect(page.locator('#flow-panel-2')).toBeVisible();
      expect(await boxStyle(second)).toEqual({ background: BLUE_TINT, border: BLUE, sign: 'none' });
      expect((await boxStyle(first)).background).toBe('rgba(0, 0, 0, 0)');
      expect((await boxStyle(first)).border).not.toBe(BLUE);
      const tops = await page.locator('.flow__tab').evaluateAll(list => list.map(el => el.getBoundingClientRect().top));
      expect(Math.max(...tops) - Math.min(...tops), `${path}: four stages share one row`).toBeLessThanOrEqual(1);
      const rowBottom = await second.evaluate(el => el.getBoundingClientRect().bottom);
      const detail = await page.locator('#flow-panel-2').boundingBox();
      expect(detail.y, `${path}: detail starts below the row`).toBeGreaterThanOrEqual(rowBottom - 1);
      // The open stage stays open when tapped again: laptop always shows one detail. It is aria-disabled, so the click is forced.
      await second.click({ force: true });
      await expect(second).toHaveAttribute('aria-expanded', 'true');
      await expect(page.locator('#flow-panel-2')).toBeVisible();
    });

    test('keyboard: Enter and Space open a stage', async ({ page }) => {
      await page.setViewportSize(LAPTOP);
      await page.goto(path);
      const third = page.locator('#flow-tab-3');
      await third.focus();
      await page.keyboard.press('Enter');
      await expect(third).toHaveAttribute('aria-expanded', 'true');
      await expect(third).toBeFocused();
      const fourth = page.locator('#flow-tab-4');
      await fourth.focus();
      await page.keyboard.press(' ');
      await expect(fourth).toHaveAttribute('aria-expanded', 'true');
      await expect(page.locator('#flow-panel-4')).toBeVisible();
      await expect(page.locator('#flow-panel-3')).toBeHidden();
    });

    test('laptop: the open stage is aria-disabled, the others are not; phone has no aria-disabled', async ({ page }) => {
      await page.setViewportSize(LAPTOP);
      await page.goto(path);
      await expect(page.locator('#flow-tab-1')).toHaveAttribute('aria-disabled', 'true');
      await expect(page.locator('#flow-tab-2')).not.toHaveAttribute('aria-disabled');
      await page.locator('#flow-tab-2').click();
      await expect(page.locator('#flow-tab-1')).not.toHaveAttribute('aria-disabled');
      await expect(page.locator('#flow-tab-2')).toHaveAttribute('aria-disabled', 'true');
      await page.setViewportSize(PHONE);
      for (const n of [1, 2, 3, 4]) {
        await expect(page.locator(`#flow-tab-${n}`)).not.toHaveAttribute('aria-disabled');
      }
      await page.locator('#flow-tab-1').click();
      await expect(page.locator('#flow-tab-1')).toHaveAttribute('aria-expanded', 'true');
      await expect(page.locator('#flow-tab-2')).toHaveAttribute('aria-expanded', 'true');
    });

    test('keyboard: a stage shows a visible focus ring when reached with Tab', async ({ page }) => {
      await page.setViewportSize(LAPTOP);
      await page.goto(path);
      await page.locator('#flow-tab-1').focus();
      await page.keyboard.press('Tab');
      const second = page.locator('#flow-tab-2');
      await expect(second).toBeFocused();
      const ring = await second.evaluate(el => ({
        focusVisible: el.matches(':focus-visible'),
        style: getComputedStyle(el).outlineStyle,
        width: getComputedStyle(el).outlineWidth,
      }));
      expect(ring).toEqual({ focusVisible: true, style: 'solid', width: '2px' });
    });

    test('laptop: stage names sit at the top of their boxes, all four alike', async ({ page }) => {
      await page.setViewportSize(LAPTOP);
      await page.goto(path);
      const offsets = await page.locator('.flow__tab').evaluateAll(list => list.map(el => {
        const style = getComputedStyle(el);
        const name = el.querySelector('.flow__name').getBoundingClientRect();
        const box = el.getBoundingClientRect();
        return name.top - box.top - parseFloat(style.paddingTop) - parseFloat(style.borderTopWidth);
      }));
      for (const offset of offsets) {
        expect(Math.abs(offset), `${path}: name starts at the top of its box`).toBeLessThanOrEqual(1);
      }
    });

    test('breakpoint: 899px is phone, 900px is laptop', async ({ page }) => {
      await page.setViewportSize({ width: 899, height: 900 });
      await page.goto(path);
      await expect(page.locator('#flow-tab-1')).not.toHaveAttribute('aria-disabled');
      await page.locator('#flow-tab-2').click();
      await expect(page.locator('#flow-tab-1')).toHaveAttribute('aria-expanded', 'true');
      await expect(page.locator('#flow-panel-1')).toBeVisible();
      await expect(page.locator('#flow-panel-2')).toBeVisible();
      await page.setViewportSize({ width: 900, height: 900 });
      await expect(page.locator('#flow-tab-2')).toHaveAttribute('aria-disabled', 'true');
      await expect(page.locator('#flow-tab-1')).toHaveAttribute('aria-expanded', 'false');
      await expect(page.locator('#flow-panel-1')).toBeHidden();
      await expect(page.locator('#flow-panel-2')).toBeVisible();
    });

    test('resize: phone to laptop keeps the last stage opened, laptop to phone keeps it too', async ({ page }) => {
      await page.setViewportSize(PHONE);
      const problems = watch(page);
      await page.goto(path);
      await page.locator('#flow-tab-3').click();
      await expect(page.locator('#flow-tab-1')).toHaveAttribute('aria-expanded', 'true');
      await page.setViewportSize(LAPTOP);
      await expect(page.locator('#flow-tab-3')).toHaveAttribute('aria-expanded', 'true');
      await expect(page.locator('#flow-tab-1')).toHaveAttribute('aria-expanded', 'false');
      await expect(page.locator('#flow-panel-1')).toBeHidden();
      await expect(page.locator('#flow-panel-3')).toBeVisible();
      await page.setViewportSize(PHONE);
      await expect(page.locator('#flow-tab-3')).toHaveAttribute('aria-expanded', 'true');
      await expect(page.locator('#flow-panel-3')).toBeVisible();
      await page.locator('#flow-tab-1').click();
      await expect(page.locator('#flow-panel-1')).toBeVisible();
      await expect(page.locator('#flow-panel-3')).toBeVisible();
      expect(problems).toEqual([]);
    });

    test('phone: a scene that opens below the screen plays once it scrolls into view', async ({ page }) => {
      await page.setViewportSize(PHONE);
      await page.goto(path);
      await page.evaluate(() => window.scrollTo(0, 0));
      const tab = page.locator('#flow-tab-4');
      const scene = page.locator('#flow-panel-4 .iso');
      // dispatchEvent opens the stage without scrolling it into view, so the scene starts below the screen
      await tab.dispatchEvent('click');
      await expect(tab).toHaveAttribute('aria-expanded', 'true');
      await expect(scene).toHaveClass(/is-waiting/);
      expect(await scene.evaluate(el => el.getBoundingClientRect().top), `${path}: scene starts below the screen`).toBeGreaterThan(PHONE.height);
      await expect(scene).not.toHaveClass(/is-playing/);
      await scene.scrollIntoViewIfNeeded();
      await expect(scene).toHaveClass(/is-playing/);
      await expect(scene).not.toHaveClass(/is-waiting/);
    });

    test('reduced motion: an opened detail does not animate', async ({ browser }) => {
      const context = await browser.newContext({ reducedMotion: 'reduce', viewport: PHONE });
      const page = await context.newPage();
      await page.goto(path);
      await page.locator('#flow-tab-2').click();
      const animation = await page.locator('#flow-panel-2').evaluate(el => getComputedStyle(el).animationName);
      expect(animation).toBe('none');
      await context.close();
    });
  });
}
