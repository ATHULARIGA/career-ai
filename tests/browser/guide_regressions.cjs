// With Playwright, Chrome and WebKit installed, run against the local app:
// node tests/browser/guide_regressions.cjs http://127.0.0.1:8768
const assert = require('node:assert/strict');
const test = require('node:test');
const { chromium, webkit } = require('playwright');

const base = new URL(process.argv[2] || 'http://127.0.0.1:8768');
assert(['localhost', '127.0.0.1'].includes(base.hostname), 'Use a local server');

async function open(page, path) {
  const response = await page.goto(path);
  assert.equal(response.status(), 200, path);
  await page.evaluate(() => document.fonts.ready.then(() => undefined));
}

async function checkArrival(page, from, destination) {
  await open(page, from || destination);
  if (from) {
    await page.locator('article a[href="' + destination + '"]').first().click();
    await page.waitForURL(new URL(destination, base).href);
  }
  // Never focus or scroll the link before measuring the actual fragment landing.
  const { header, heading, visible } = await page.evaluate(async () => {
    await document.fonts.ready;
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    const target = document.querySelector(location.hash);
    const heading = (target.querySelector('h2') || target).getBoundingClientRect().top;
    const header = document.querySelector('.navbar').getBoundingClientRect().bottom;
    const link = document.querySelector('article a[download]');
    const lines = Array.from(link.getClientRects());
    const visible = lines.length > 0 && lines.every(r =>
      r.top >= header && r.bottom <= innerHeight &&
      document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2)?.closest('a') === link
    );
    return { header, heading, visible };
  });
  assert(heading >= header && visible, JSON.stringify({ header, heading, visible }));
}

async function checkMenu(page, path) {
  await open(page, path);
  const controls = page.locator('.navbar .logo, #themeToggle, .navbar .nav-pill-btn, #mobileMenuToggle');
  const bounds = await controls.evaluateAll(items => items.map(item => {
    const { left, right, width } = item.getBoundingClientRect();
    return { left, right, width };
  }));
  assert.equal(bounds.length, 4);
  let edge = 0;
  for (const { left, right, width } of bounds) {
    assert(width > 0 && left >= edge && right <= page.viewportSize().width, JSON.stringify(bounds));
    edge = right;
  }
  assert(bounds.at(-1).width >= 36);
  const menu = page.locator('#mobileMenuToggle');
  for (const expanded of [true, false]) {
    await menu.tap();
    assert.equal(await menu.getAttribute('aria-expanded'), String(expanded));
    assert.equal(await page.locator('#navLinks').isVisible(), expanded);
  }
}

// The tested labels all sit on opaque, solid fills.
function luminance(rgb) {
  assert.match(rgb, /^rgb\(/);
  const [r, g, b] = rgb.match(/\d+/g).map(value => {
    const c = Number(value) / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

async function checkContrast(locator) {
  await locator.waitFor({ state: 'visible' });
  const colors = await locator.evaluate(el => {
    const style = getComputedStyle(el);
    return [style.color, style.backgroundColor];
  });
  const [a, b] = colors.map(luminance);
  const ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
  assert(ratio >= 4.5, locator + ' contrast ' + ratio.toFixed(2) + ' ' + colors.join(' on '));
}

for (const engine of [chromium, webkit]) {
  test(engine.name(), async t => {
    const browser = await engine.launch(engine === chromium ? { channel: 'chrome' } : {});
    t.after(() => browser.close());
    for (const width of [1440, 390, 320]) {
      for (const theme of ['light', 'dark']) {
        const mobile = width < 500;
        const page = await browser.newPage({
          baseURL: base.origin, colorScheme: theme, reducedMotion: 'reduce',
          isMobile: mobile, hasTouch: mobile, viewport: { width, height: mobile ? 844 : 900 },
        });
        page.setDefaultTimeout(10000);
        await page.route('**/*', route => {
          const url = new URL(route.request().url());
          const assets = ['fonts.googleapis.com', 'fonts.gstatic.com', 'd3js.org', 'cdn.jsdelivr.net', 'cdnjs.cloudflare.com'];
          return url.origin === base.origin || assets.includes(url.hostname) ? route.continue() : route.abort();
        });
        const check = (label, callback) => t.test([width, theme, label].join(' '), async () => {
          await callback();
          assert.equal(await page.locator('html.theme-dark').count(), Number(theme === 'dark'));
        });
        for (const from of ['/resume/ats-resume-format', '/roadmap/python-developer/resume-examples']) {
          await check(from, () => checkArrival(page, from, '/resume/for-freshers#template'));
        }
        await check('CSV', () => checkArrival(page, null, '/resume/sql-project#dataset'));
        if (mobile) {
          for (const path of ['/', '/resume/demo']) {
            await check('menu ' + path, () => checkMenu(page, path));
          }
        }
        await check('filter', async () => {
          await open(page, '/roadmap');
          const selected = page.locator('.rm-filter-btn[aria-pressed=true]');
          await checkContrast(selected);
          await page.locator('.rm-filter-btn[data-filter="devops-engineer"]').click();
          assert.equal(await selected.getAttribute('data-filter'), 'devops-engineer');
          await checkContrast(selected);
        });
        await check('role and view', async () => {
          await open(page, '/roadmap/devops-engineer');
          for (const view of ['structured', 'classic']) {
            const button = page.locator('.rm-views [data-view="' + view + '"]');
            await button.click();
            assert.equal(await button.getAttribute('aria-pressed'), 'true');
            await checkContrast(button);
            await checkContrast(page.locator('#detail-svg .node-root'));
          }
        });
        await page.close();
      }
    }
  });
}
