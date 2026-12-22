const fs = require('fs');
const {pathToFileURL} = require('url');
const {openBrowser} = require('@remotion/renderer');

async function main() {
  const [htmlPath, outPath, wStr, hStr] = process.argv.slice(2);
  if (!htmlPath || !outPath || !wStr || !hStr) {
    throw new Error('Usage: node render_html.js <htmlPath> <outPath> <width> <height>');
  }
  const width = parseInt(wStr, 10);
  const height = parseInt(hStr, 10);
  const browser = await openBrowser('headless-shell');
  try {
    const page = await browser.newPage({logLevel: 'error'});
    await page.setViewport({width, height, deviceScaleFactor: 1});
    await page.goto({url: pathToFileURL(htmlPath).href, waitUntil: 'networkidle0'});
    await page.evaluate(() => document.fonts.ready);
    const res = await page._client().send('Page.captureScreenshot', {format: 'png'});
    fs.writeFileSync(outPath, Buffer.from(res.value.data, 'base64'));
  } finally {
    await browser.close({silent: true});
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
