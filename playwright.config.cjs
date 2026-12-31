const { defineConfig } = require('@playwright/test');

module.exports = defineConfig({
  testDir: './tests',
  use: { baseURL: 'http://127.0.0.1:4173', headless: true },
  webServer: {
    // Builds a copy in a temp folder with a fixed day (BUILD_DATE=2026-12-27, so the offer line stays after 1 Feb 2027)
    // and serves it. The repo itself is never written to.
    command: 'bash tests/serve-test-site.sh',
    url: 'http://127.0.0.1:4173',
    reuseExistingServer: !process.env.CI,
  },
});
