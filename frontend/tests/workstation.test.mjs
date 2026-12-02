import assert from 'node:assert/strict';
import { mkdir } from 'node:fs/promises';
import { after, before, test } from 'node:test';
import { chromium } from 'playwright';
import { preview } from 'vite';

let server;
let browser;
let url;

before(async () => {
  server = await preview({ preview: { host: '127.0.0.1', port: 0, strictPort: true } });
  const { port } = server.httpServer.address();
  url = `http://127.0.0.1:${port}/`;
  browser = await chromium.launch({
    channel: process.env.RADIO_BROWSER_CHANNEL || undefined,
    args: ['--enable-webgl', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
  });
  await mkdir('test-results', { recursive: true });
});

after(async () => {
  try {
    await browser?.close();
  } finally {
    await server?.close();
  }
});

async function openScene(page) {
  await page.goto(url);
  await page.locator('[data-ready="true"]').waitFor();
  await page.getByRole('button', { name: 'Select TX-01 in viewport' }).waitFor();
  await page.getByRole('button', { name: 'Select RX-01 in viewport' }).waitFor();
}

function expectPressed(locator, expected) {
  return locator.and(locator.page().locator(`[aria-pressed="${expected}"]`)).waitFor();
}

async function markerMoves(page, marker, action) {
  const previous = await marker.getAttribute('style');
  await action();
  await page.waitForFunction((oldStyle) =>
    document.querySelector('[aria-label="Select TX-01 in viewport"]').getAttribute('style') !== oldStyle,
  previous);
  return previous;
}

test('desktop workstation renders and edits both radio nodes', async () => {
  const page = await browser.newPage({ viewport: { width: 1440, height: 960 } });
  const problems = [];
  page.on('pageerror', (error) => problems.push(error.message));
  page.on('console', (message) => {
    if (message.type() === 'error') problems.push(`${message.text()} ${message.location().url}`);
  });
  try {
    await openScene(page);
    assert.equal(await page.title(), 'RadioTwin-6G | Scene Workstation');
    assert.match(await page.getByTestId('inspector-z').innerText(), /^18 m$/);
    assert.equal(await page.getByText('Solver inactive').count(), 1);
    assert.ok(await page.locator('canvas').evaluate((canvas) =>
      canvas.getContext('webgl2') instanceof WebGL2RenderingContext
      && canvas.width > 0 && canvas.height > 0));
    await page.screenshot({ path: 'test-results/workstation-desktop.png' });

    const tx = page.getByRole('button', { name: 'Select TX-01 in viewport' });
    const rx = page.getByRole('button', { name: 'Select RX-01 in viewport' });
    const grid = page.getByRole('button', { name: 'Show ground grid' });
    const top = page.getByRole('button', { name: 'Top', exact: true });
    const perspective = page.getByRole('button', { name: 'Perspective' });
    const frame = page.getByRole('button', { name: 'Frame scene' });
    const apply = page.getByRole('button', { name: 'Apply position' });
    const x = page.getByRole('spinbutton', { name: 'X coordinate (m)' });
    const z = page.getByRole('spinbutton', { name: 'Z coordinate (m)' });
    const frequency = page.getByRole('spinbutton', { name: 'Carrier frequency (GHz)' });
    const power = page.getByRole('spinbutton', { name: 'Transmit power (dBm)' });
    assert.equal(await frequency.inputValue(), '3');
    assert.equal(await power.inputValue(), '30');

    await x.fill('-20.5');
    await markerMoves(page, tx, () => x.press('Enter'));
    assert.equal(await page.getByTestId('inspector-x').innerText(), '-20.5 m');
    await z.fill('61');
    await apply.click();
    assert.equal(await page.getByRole('alert').innerText(), 'Z must be between 0 and 60 m.');
    assert.equal(await page.getByTestId('inspector-z').innerText(), '18 m');
    await z.fill('');
    await apply.click();
    assert.equal(await page.getByRole('alert').count(), 1);
    assert.equal(await page.getByTestId('inspector-z').innerText(), '18 m');

    await rx.click();
    await expectPressed(rx, true);
    assert.equal(await x.inputValue(), '3');
    assert.equal(await page.getByTestId('inspector-z').innerText(), '2 m');
    const oldRxStyle = await rx.getAttribute('style');
    await z.fill('3.5');
    await apply.click();
    assert.equal(await page.getByTestId('inspector-z').innerText(), '3.5 m');
    await page.waitForFunction((style) =>
      document.querySelector('[aria-label="Select RX-01 in viewport"]').getAttribute('style') !== style,
    oldRxStyle);
    await page.getByRole('button', { name: /TX-01 Base station/ }).click();
    assert.equal(await x.inputValue(), '-20.5');
    await frequency.fill('0');
    assert.equal(await frequency.getAttribute('aria-invalid'), 'true');
    await frequency.fill('5.8');
    assert.equal(await frequency.getAttribute('aria-invalid'), 'false');
    await power.fill('-3');
    assert.equal(await power.getAttribute('aria-invalid'), 'false');
    assert.equal(await page.getByText('Solver inactive').count(), 1);

    const canvas = page.locator('canvas');
    const bounds = await canvas.boundingBox();
    assert.ok(bounds);
    const [cx, cy] = [bounds.x + bounds.width * 0.51, bounds.y + bounds.height * 0.48];
    const drag = async (button) => {
      await page.mouse.move(cx, cy);
      await page.mouse.down({ button });
      await page.mouse.move(cx + 60, cy + 24, { steps: 5 });
      await page.mouse.up({ button });
    };
    const originalStyle = await markerMoves(page, tx, () => drag('left'));
    await markerMoves(page, tx, () => page.mouse.wheel(0, -135));
    await markerMoves(page, tx, () => drag('right'));
    await markerMoves(page, tx, () => canvas.press('+'));
    await markerMoves(page, tx, () => canvas.press('ArrowLeft'));
    await markerMoves(page, tx, () => frame.click());
    await page.waitForFunction((style) =>
      document.querySelector('[aria-label="Select TX-01 in viewport"]').getAttribute('style') === style,
    originalStyle);

    const gridOn = await canvas.screenshot();
    await grid.click();
    await expectPressed(grid, false);
    assert.notDeepEqual(await canvas.screenshot(), gridOn);

    await markerMoves(page, tx, () => top.click());
    await expectPressed(top, true);
    await markerMoves(page, tx, () => perspective.click());
    await expectPressed(perspective, true);
    await top.click();
    await expectPressed(top, true);
    await page.getByRole('button', { name: /RX-01 Street receiver/ }).click();
    assert.equal(await frequency.inputValue(), '5.8');
    assert.equal(await power.inputValue(), '-3');
    await page.getByRole('button', { name: 'Reset scene' }).click();
    await expectPressed(perspective, true);
    await expectPressed(grid, true);
    await expectPressed(tx, true);
    assert.equal(await x.inputValue(), '-30');
    assert.equal(await z.inputValue(), '18');
    assert.equal(await frequency.inputValue(), '3');
    assert.equal(await power.inputValue(), '30');
    await page.getByRole('button', { name: /RX-01 Street receiver/ }).click();
    assert.equal(await z.inputValue(), '2');
    assert.deepEqual(problems, []);
  } finally {
    await page.close();
  }
});

test('mobile layout remains within the viewport', async () => {
  const page = await browser.newPage({
    viewport: { width: 390, height: 844 }, deviceScaleFactor: 1,
    isMobile: true, hasTouch: true, reducedMotion: 'reduce',
  });
  try {
    await openScene(page);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 390);
    assert.equal(await page.getByText('Pinch to zoom', { exact: false }).isVisible(), true);
    await page.screenshot({ path: 'test-results/workstation-mobile.png' });
  } finally {
    await page.close();
  }
});

test('unavailable WebGL leaves the coordinate editor usable', async () => {
  const page = await browser.newPage();
  await page.addInitScript(() => {
    const getContext = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (type, ...args) {
      return type === 'webgl2' ? null : getContext.call(this, type, ...args);
    };
  });
  try {
    await page.goto(url);
    await page.getByRole('alert').filter({ hasText: '3D viewport unavailable' }).waitFor();
    assert.equal(await page.getByRole('button', { name: 'Perspective' }).isDisabled(), true);
    await page.getByRole('spinbutton', { name: 'Z coordinate (m)' }).fill('22');
    await page.getByRole('button', { name: 'Apply position' }).click();
    assert.equal(await page.getByTestId('inspector-z').innerText(), '22 m');
  } finally {
    await page.close();
  }
});
