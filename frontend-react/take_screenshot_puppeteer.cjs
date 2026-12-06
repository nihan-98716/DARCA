const puppeteer = require('puppeteer-core');

(async () => {
  const browser = await puppeteer.launch({
    executablePath: 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
    headless: 'new',
    args: ['--no-sandbox', '--disable-setuid-sandbox', '--window-size=1600,1050']
  });

  const page = await browser.newPage();
  await page.setViewport({ width: 1600, height: 1050 });

  page.on('console', msg => console.log('[PAGE CONSOLE]', msg.type(), msg.text()));
  page.on('pageerror', err => console.error('[PAGE ERROR]', err.message));

  console.log('Navigating to http://localhost:5500 ...');
  await page.goto('http://localhost:5500', { waitUntil: 'networkidle0', timeout: 15000 });

  console.log('Waiting for .display-title selector...');
  await page.waitForSelector('.display-title', { timeout: 10000 });

  // Settle time for animations/fonts
  await new Promise(r => setTimeout(r, 2000));

  const outPath = 'C:\\Users\\ASUS\\.gemini\\antigravity\\brain\\ea581d4f-9500-457e-95c9-8184941a8b70\\main_display.png';
  await page.screenshot({ path: outPath, fullPage: false });
  console.log(`Saved screenshot to ${outPath}`);

  await browser.close();
  process.exit(0);
})().catch(err => {
  console.error('Fatal error:', err);
  process.exit(1);
});
