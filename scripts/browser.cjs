// Connect only to a user-selected local debugging browser.
const { chromium } = require(process.env.MEDIA_COMPANION_PLAYWRIGHT || 'playwright-core');
const fs = require('node:fs');
async function main() {
  const request = JSON.parse(fs.readFileSync(0, 'utf8'));
  const endpoint = new URL(process.env.MEDIA_COMPANION_CDP);
  if (endpoint.protocol !== 'http:' || !['localhost','127.0.0.1','[::1]'].includes(endpoint.hostname))
    throw Error('Use an HTTP loopback CDP endpoint');
  const browser = await chromium.connectOverCDP(endpoint.href, {timeout: 5000});
  const pages = browser.contexts().flatMap(c => c.pages());
  const matches = pages.filter(page => {
    if (request.url) return page.url() === request.url;
    return /^https:\/\/(?:www\.|m\.)?(?:youtube\.com\/(?:watch\?|shorts\/)|bilibili\.com\/video\/)/.test(page.url());
  });
  if (matches.length !== 1) throw Error('Found '+matches.length+' matching tabs. Supply the exact video URL with MEDIA_COMPANION_URL, or use a dedicated window with one matching video.');
  const page = matches[0];
  const value = await page.evaluate(request.js);
  if (request.crop && !JSON.parse(value).error) {
    const before = JSON.parse(value);
    const video = page.locator('video').nth(before.index);
    const box = await video.boundingBox();
    const viewport = await page.evaluate(() => ({width:innerWidth,height:innerHeight}));
    if (!box || box.x<0 || box.y<0 || box.x+box.width>viewport.width || box.y+box.height>viewport.height)
      throw Error('Video must be fully in viewport for cropped capture');
    const image = await page.screenshot({clip:box,type:'jpeg',timeout:5000});
    const after = JSON.parse(await page.evaluate(request.js));
    if (after.error || before.state.url!==after.state.url || before.index!==after.index ||
        before.src!==after.src || JSON.stringify(before.rect)!==JSON.stringify(after.rect))
      throw Error('Video changed during capture');
    return JSON.stringify({state:before.state,end_time:after.state.time,image:'data:image/jpeg;base64,'+image.toString('base64')});
  }
  return value;
}
main().then(value => process.stdout.write(value, () => process.exit(0))).catch(e => {console.error(e.message);process.exit(1)});
