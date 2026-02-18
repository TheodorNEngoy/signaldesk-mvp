import fs from 'node:fs';
import path from 'node:path';
import { chromium } from 'playwright';

const outDir = path.resolve('docs/videos');
fs.mkdirSync(outDir, { recursive: true });

const browser = await chromium.launch({ headless: true });
const context = await browser.newContext({
  viewport: { width: 1280, height: 720 },
  recordVideo: {
    dir: outDir,
    size: { width: 1280, height: 720 },
  },
});

const page = await context.newPage();
await page.goto('http://127.0.0.1:8080', { waitUntil: 'networkidle' });
await page.waitForTimeout(900);

await page.click('#simulate-btn');
await page.waitForTimeout(1400);

await page.getByRole('button', { name: 'Analyze' }).first().click();
await page.waitForTimeout(1800);

await page.getByRole('button', { name: 'Generate GitLab Draft' }).first().click();
await page.waitForTimeout(2600);

const video = page.video();
await context.close();
await browser.close();

const tmpVideoPath = await video.path();
const finalVideoPath = path.resolve('docs/videos/signaldesk_demo.webm');
fs.copyFileSync(tmpVideoPath, finalVideoPath);
console.log(finalVideoPath);
