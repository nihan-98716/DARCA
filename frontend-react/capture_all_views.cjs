const puppeteer = require('puppeteer-core');

(async () => {
  const browser = await puppeteer.launch({
    executablePath: 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
    headless: 'new',
    args: ['--no-sandbox', '--disable-setuid-sandbox', '--window-size=1600,1050']
  });

  const page = await browser.newPage();
  await page.setViewport({ width: 1600, height: 1050 });

  await page.goto('http://localhost:5500', { waitUntil: 'networkidle0', timeout: 15000 });
  await page.waitForSelector('.metrics-strip', { timeout: 10000 });
  await new Promise(r => setTimeout(r, 1000));

  const baseDir = 'C:\\Users\\ASUS\\.gemini\\antigravity\\brain\\ea581d4f-9500-457e-95c9-8184941a8b70';

  // 1. Genesis Tab
  const tabs = await page.$$('.nav-tab-btn');
  if (tabs[1]) {
    await tabs[1].click();
    await new Promise(r => setTimeout(r, 1200));
    await page.screenshot({ path: `${baseDir}\\genesis_view.png` });
    console.log('Saved genesis_view.png');
  }

  // 2. Custody Tab
  if (tabs[2]) {
    await tabs[2].click();
    await new Promise(r => setTimeout(r, 1200));
    await page.screenshot({ path: `${baseDir}\\custody_view.png` });
    console.log('Saved custody_view.png');
  }

  // 3. Forensics Tab
  if (tabs[3]) {
    await tabs[3].click();
    await new Promise(r => setTimeout(r, 1200));
    await page.screenshot({ path: `${baseDir}\\forensics_view.png` });
    console.log('Saved forensics_view.png');
  }

  await browser.close();
  process.exit(0);
})().catch(err => {
  console.error('Fatal error:', err);
  process.exit(1);
});
