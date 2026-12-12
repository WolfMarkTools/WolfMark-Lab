// #19 UI Proof real-browser adapter (playwright-core + installed Chromium).
// Serves fixture pages locally, runs journeys, emits observations JSON + screenshots.
const http = require('http');
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright-core');

const PAGES = {
  '/good': `<!doctype html><html><body><h1>Checkout</h1>
    <button id="pay">Pay now</button><div id="status"></div>
    <script>document.getElementById('pay').onclick = () => {
      document.getElementById('status').textContent = 'Payment confirmed'; };</script>
    </body></html>`,
  '/broken': `<!doctype html><html><body><h1>Checkout</h1><p>Coming soon</p></body></html>`,
  '/noisy': `<!doctype html><html><body><h1>Checkout</h1>
    <button id="pay">Pay now</button><div id="status"></div>
    <script>console.error('payment widget exploded');
      fetch('/api/pay').catch(()=>{});
      document.getElementById('pay').onclick = () => {
        document.getElementById('status').textContent = 'Payment confirmed'; };</script>
    </body></html>`,
};

const server = http.createServer((req, res) => {
  if (req.url === '/api/pay') { res.writeHead(500); res.end('err'); return; }
  const body = PAGES[req.url];
  if (!body) { res.writeHead(404); res.end(); return; }
  res.writeHead(200, { 'Content-Type': 'text/html' }); res.end(body);
});

async function journey(browser, base, route, viewport, shotName, evDir) {
  const page = await browser.newPage({ viewport });
  const consoleErrors = [], failedRequests = [];
  page.on('console', m => { if (m.type() === 'error') consoleErrors.push(m.text()); });
  page.on('pageerror', e => consoleErrors.push('pageerror: ' + e.message));
  page.on('requestfailed', r => failedRequests.push(r.url().replace(base, '') + ' FAILED'));
  page.on('response', r => { if (r.status() >= 400) failedRequests.push(r.url().replace(base, '') + ' ' + r.status()); });
  await page.goto(base + route, { waitUntil: 'networkidle' });
  const before = await page.evaluate(() => document.body.innerText);
  let interacted = false, after = before;
  const btn = await page.$('#pay');
  if (btn) { await btn.click(); interacted = true; await page.waitForTimeout(150);
             after = await page.evaluate(() => document.body.innerText); }
  const shot = path.join(evDir, shotName);
  await page.screenshot({ path: shot });
  await page.close();
  return { route, viewport: viewport.label, dom_text_before: before, dom_text: after,
           screenshot_taken: true, screenshot: shotName, interacted,
           console_errors: consoleErrors, failed_requests: failedRequests };
}

(async () => {
  const evDir = path.join(__dirname, 'evidence'); fs.mkdirSync(evDir, { recursive: true });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const base = `http://127.0.0.1:${server.address().port}`;
  const exe = process.env.PLAYWRIGHT_CHROMIUM_PATH;
  const browser = await chromium.launch({
    ...(exe ? { executablePath: exe } : {}),
    args: ['--no-sandbox'],
  });
  const viewports = [
    { label: 'desktop', width: 1280, height: 800 },
    { label: 'mobile', width: 390, height: 844 },
  ];
  const out = { base, browser_launched: true, journeys: [] };
  for (const route of ['/good', '/broken', '/noisy']) {
    for (const vp of viewports) {
      const obs = await journey(browser, base, route, vp,
        `${route.slice(1)}-${vp.label}.png`.replace('/', ''), evDir);
      out.journeys.push(obs);
      console.log(route, vp.label, 'interacted=' + obs.interacted,
                  'console=' + JSON.stringify(obs.console_errors),
                  'failed=' + JSON.stringify(obs.failed_requests));
    }
  }
  await browser.close(); server.close();
  fs.writeFileSync(path.join(__dirname, 'observations.json'), JSON.stringify(out, null, 1));
  console.log('wrote observations.json + screenshots to', evDir);
})().catch(e => { console.error(e); process.exit(1); });
