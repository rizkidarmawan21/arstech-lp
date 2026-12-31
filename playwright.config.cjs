const { defineConfig } = require('@playwright/test');

module.exports = defineConfig({
  testDir: './tests',
  use: { baseURL: 'http://127.0.0.1:4173', headless: true },
  webServer: {
    // Fixed build day, so the offer line stays in the test server's HTML after 1 Feb 2027 (build.py drops it from that day).
    // It is the day the committed output was built.
    command: 'BUILD_DATE=2026-12-27 python3 build.py && python3 -m http.server 4173 --bind 127.0.0.1',
    url: 'http://127.0.0.1:4173',
    reuseExistingServer: !process.env.CI,
  },
});
