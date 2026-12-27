const { test, expect } = require('@playwright/test');

const SECTION = '#product-story';

const PAGES = [
  {
    path: '/work/',
    text: [
      'Product story',
      'TapReview: one card, a link you can change',
      'An Arstech product, not client work.',
      'The need',
      'Satisfied customers do not always write a review. They first have to find the business name on Google Maps, and asking for reviews one by one is easy to forget.',
      'What we made',
      'An acrylic card with NFC and a QR code. Customers hold their phone to the card or scan the code, and the Google review page opens in the browser, with no app to install. The address on the card is fixed, but business owners can change where it leads by themselves. When the business moves, the card does not need to be reprinted.',
      'Our decision',
      'All customers go to the same review page, whatever their rating. We do not filter out less positive reviews.',
      'Where it stands',
      'TapReview can already be ordered. We do not promise a higher rating, because good reviews still depend on the service.',
    ],
  },
  {
    path: '/id/karya/',
    text: [
      'Cerita produk',
      'TapReview: satu kartu, tautannya dapat diganti',
      'Produk Arstech, bukan pekerjaan untuk klien.',
      'Kebutuhan',
      'Pelanggan yang puas belum tentu menulis ulasan. Mereka harus mencari nama usaha di Google Maps terlebih dahulu, sementara meminta ulasan satu per satu mudah terlupa.',
      'Yang kami buat',
      'Kartu akrilik dengan NFC dan kode QR. Pelanggan menempelkan ponsel atau memindai kode, lalu halaman ulasan Google terbuka di browser tanpa perlu memasang aplikasi. Alamat pada kartu bersifat tetap, tetapi tujuannya dapat diganti sendiri oleh pemilik usaha. Saat usaha pindah lokasi, kartunya tidak perlu dicetak ulang.',
      'Keputusan kami',
      'Semua pelanggan menuju halaman ulasan yang sama, apa pun penilaian mereka. Kami tidak menyaring ulasan yang kurang baik.',
      'Kondisi saat ini',
      'TapReview sudah dapat dipesan. Kami tidak menjanjikan kenaikan rating, karena ulasan yang baik tetap bergantung pada pelayanan.',
    ],
  },
];

for (const entry of PAGES) {
  test(`${entry.path} product story text matches the brief exactly and holds one story`, async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto(entry.path);
    const section = page.locator(SECTION);
    await expect(section).toHaveCount(1);
    await expect(page.locator('.story')).toHaveCount(1);
    await expect(section.locator('h2')).toHaveCount(1);
    await expect(section.locator('h2')).toHaveText(entry.text[1]);
    await expect(section.locator('dl')).toHaveCount(1);
    await expect(section.locator('dl > div')).toHaveCount(4);

    const text = (await section.innerText()).replace(/\s+/g, ' ').trim();
    expect(text).toBe(entry.text.join(' '));
    const blocks = await section.locator('p, h2, dt, dd').allInnerTexts();
    expect(blocks.map(b => b.trim())).toEqual(entry.text);
  });
}

test('product story sits between the work list and the closing section', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/work/');
  const order = await page.evaluate(() => {
    const story = document.querySelector('#product-story');
    const list = document.querySelector('.works');
    const cta = story.nextElementSibling;
    return {
      afterList: Boolean(list.compareDocumentPosition(story) & Node.DOCUMENT_POSITION_FOLLOWING),
      beforeCta: cta.classList.contains('section--alt'),
    };
  });
  expect(order).toEqual({ afterList: true, beforeCta: true });
});

for (const width of [390, 1440]) {
  test(`product story has no sideways scroll at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    for (const entry of PAGES) {
      await page.goto(entry.path);
      const scroll = await page.evaluate(() => ({
        scrollWidth: document.documentElement.scrollWidth,
        width: document.documentElement.clientWidth,
      }));
      expect(scroll.scrollWidth).toBeLessThanOrEqual(scroll.width);
    }
  });
}
