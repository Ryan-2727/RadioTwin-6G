import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { mkdir, readFile } from 'node:fs/promises';
import { after, before, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';
import { preview } from 'vite';

let api;
let server;
let browser;
let url;

before(async () => {
  const venvPython = process.platform === 'win32' ? '../../.venv/Scripts/python.exe' : '../../.venv/bin/python';
  const python = process.env.RADIO_PYTHON || fileURLToPath(new URL(venvPython, import.meta.url));
  api = spawn(python, [
    '-m', 'uvicorn', 'backend.api:app', '--host', '127.0.0.1', '--port', '0', '--no-access-log', '--no-use-colors',
  ], {
    cwd: new URL('../../', import.meta.url), windowsHide: true, stdio: ['ignore', 'ignore', 'pipe'],
  });
  const apiPort = await new Promise((resolve, reject) => {
    let output = '';
    const timer = setTimeout(() => reject(new Error(`Propagation API did not start:\n${output}`)), 10000);
    api.stderr.on('data', (chunk) => {
      output += chunk;
      const match = /Uvicorn running on http:\/\/127\.0\.0\.1:(\d+)/.exec(output);
      if (match) {
        clearTimeout(timer);
        resolve(Number(match[1]));
      }
    });
    api.once('error', (error) => {
      clearTimeout(timer);
      reject(error);
    });
    api.once('exit', (code) => {
      clearTimeout(timer);
      reject(new Error(`Propagation API exited with code ${code}:\n${output}`));
    });
  });
  server = await preview({
    preview: { host: '127.0.0.1', port: 0, strictPort: true, proxy: { '/api': `http://127.0.0.1:${apiPort}` } },
  });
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
    try {
      await server?.close();
    } finally {
      if (api?.pid && api.exitCode === null && api.signalCode === null) {
        const exited = once(api, 'exit');
        api.kill();
        await exited;
      }
    }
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

test('road sensing compares matched clutter conditions and updates visibility by sample', async () => {
  const page = await browser.newPage({ viewport: { width: 1440, height: 960 } });
  const endpoint = '/api/isac/ofdm/road';
  const issues = [];
  page.on('pageerror', (error) => issues.push(error.message));
  try {
    await page.goto(`${url}?mode=isac&experiment=road`);
    const run = page.getByRole('button', { name: 'Compare clutter conditions' });
    const [response] = await Promise.all([
      page.waitForResponse((reply) => reply.url().endsWith(endpoint)), run.click(),
    ]);
    assert.equal(response.status(), 200);
    const result = await response.json();
    assert.equal(result.configuration.sample_index, 14);
    assert.deepEqual(result.vehicle.position_m, [18, 3, 2]);
    assert.equal(result.vehicle.direct_visible, true);
    const table = page.getByRole('table', { name: 'Clutter comparison' });
    await table.waitFor();
    assert.match(await table.getByRole('row', { name: /Static clutter/ }).innerText(), /Miss/);
    assert.match(await table.getByRole('row', { name: /Zero-Doppler suppression/ }).innerText(), /Hit/);
    assert.match(await table.getByRole('row', { name: /Complex MTI/ }).innerText(), /Hit/);
    let roadRequests = 0;
    page.on('request', (request) => { if (request.url().endsWith(endpoint)) roadRequests++; });
    await page.getByRole('button', { name: 'Zero-Doppler suppression' }).click();
    await page.getByRole('img', { name: /1 detector candidates/ }).waitFor();
    assert.equal(roadRequests, 0);
    const [download] = await Promise.all([
      page.waitForEvent('download'), page.getByRole('button', { name: 'Export road JSON' }).click(),
    ]);
    assert.deepEqual(JSON.parse(await readFile(await download.path(), 'utf8')), result);
    await page.screenshot({ path: 'test-results/road-sensing-desktop.png', fullPage: true });
    await page.setViewportSize({ width: 390, height: 844 });
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 390);
    await page.screenshot({ path: 'test-results/road-sensing-mobile.png', fullPage: true });

    await page.getByRole('slider', { name: 'Vehicle sample' }).press('ArrowRight');
    await table.waitFor({ state: 'hidden' });
    await page.getByText('Inputs changed', { exact: true }).waitFor();
    await run.click();
    await page.getByText('Blocked · B9', { exact: true }).waitFor();
    assert.match(await table.innerText(), /Blocked/);
    if (process.env.RADIO_TEST_RT === '1') {
      await page.getByLabel('Clutter source').selectOption('rt');
      await table.waitFor({ state: 'hidden' });
      const [rtResponse] = await Promise.all([
        page.waitForResponse((reply) => reply.url().endsWith(endpoint)), run.click(),
      ]);
      const coupled = await rtResponse.json();
      assert.equal(coupled.mode, 'ray_traced');
      assert.ok(coupled.rt_clutter.paths.length > 0);
    }
    const invalid = await page.request.post(`${url}api/isac/ofdm/road`, { data: { sample_index: 23 } });
    assert.equal(invalid.status(), 422);
    assert.deepEqual(issues, []);
  } finally {
    await page.close();
  }
});

test('joint OFDM shows shared-frame BER, repeatable CFAR peaks and noise-only results', async () => {
  const page = await browser.newPage({ viewport: { width: 1440, height: 960 } });
  const endpoint = '/api/isac/ofdm/joint';
  const issues = [];
  page.on('pageerror', (error) => issues.push(error.message));
  try {
    await page.goto(`${url}?mode=isac&experiment=joint`);
    const run = page.getByRole('button', { name: 'Run joint experiment' });
    const [response] = await Promise.all([
      page.waitForResponse((reply) => reply.url().endsWith(endpoint)), run.click(),
    ]);
    assert.equal(response.status(), 200);
    const result = await response.json();
    assert.equal(result.configuration.targets.length, 2);
    assert.equal(result.communication.bit_count, 128 * 256);
    assert.equal(result.communication.ber, result.communication.bit_errors / result.communication.bit_count);
    assert.match(result.metadata.frame_bits_sha256, /^[a-f0-9]{64}$/);
    const stats = page.getByLabel('Communication link statistics');
    await stats.waitFor();
    assert.match(await stats.innerText(), /32,768/);
    assert.ok((await stats.innerText()).includes(result.communication.ber.toExponential(3)));
    const table = page.getByRole('table', { name: 'CA-CFAR detections' });
    const values = await table.getByRole('cell').allInnerTexts();
    assert.ok(values.includes('78.07') && values.includes('-11.71'));
    assert.ok(values.includes('156.14') && values.includes('16.39'));
    const [download] = await Promise.all([
      page.waitForEvent('download'), page.getByRole('button', { name: 'Export joint JSON' }).click(),
    ]);
    assert.deepEqual(JSON.parse(await readFile(await download.path(), 'utf8')), result);
    await page.screenshot({ path: 'test-results/ofdm-joint-desktop.png', fullPage: true });
    await page.setViewportSize({ width: 390, height: 844 });
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 390);
    await page.screenshot({ path: 'test-results/ofdm-joint-mobile.png', fullPage: true });

    await page.getByLabel('Targets', { exact: true }).selectOption('0');
    await page.getByLabel('Communication Eb/N₀').selectOption('');
    await stats.waitFor({ state: 'hidden' });
    const [noiseResponse] = await Promise.all([
      page.waitForResponse((reply) => reply.url().endsWith(endpoint)), run.click(),
    ]);
    const noise = await noiseResponse.json();
    assert.deepEqual(noise.configuration.targets, []);
    assert.equal(noise.communication.bit_errors, 0);
    assert.equal(noise.metadata.frame_bits_sha256, result.metadata.frame_bits_sha256);
    await stats.waitFor();
    assert.match(await stats.innerText(), /0\.000e\+0/);
    const processing = page.getByRole('region', { name: 'Joint experiment setup' });
    await processing.getByText('Signal processing', { exact: true }).click();
    await processing.getByLabel('Window function').selectOption('hamming');
    await processing.getByLabel('CFAR mode').selectOption('so');
    await processing.getByLabel('Modulation').selectOption('16qam');
    await processing.getByLabel('Sensing receiver').selectOption('mf');
    await processing.getByLabel('Sub-bin interpolation').check();
    await stats.waitFor({ state: 'hidden' });
    if (process.env.RADIO_TEST_RT === '1') {
      await page.getByLabel('Communication channel').selectOption('rt');
      await page.getByLabel('RT maximum depth').selectOption('3');
    }
    const [enhancedResponse] = await Promise.all([
      page.waitForResponse((reply) => reply.url().endsWith(endpoint)), run.click(),
    ]);
    assert.equal(enhancedResponse.status(), 200);
    const enhanced = await enhancedResponse.json();
    assert.equal(enhanced.configuration.window, 'hamming');
    assert.equal(enhanced.configuration.receiver_mode, 'mf');
    assert.equal(enhanced.cfar.mode, 'so');
    assert.equal(enhanced.communication.bit_count, 131072);
    assert.equal(enhanced.communication.bit_errors, 0);
    if (process.env.RADIO_TEST_RT === '1') {
      assert.equal(enhanced.mode, 'ray_traced');
      assert.equal(enhanced.rt_channel.max_depth, 3);
    }
    const invalid = await page.request.post(`${url}api/isac/ofdm/joint`, {
      data: { targets: [{ range_m: 300, velocity_m_s: 0 }] },
    });
    assert.equal(invalid.status(), 422);
    assert.deepEqual(issues, []);
  } finally {
    await page.close();
  }
});

test('v7 shared viewport, road replay, CPU or CUDA capability, and spectrum export at 390 px', async () => {
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
  const problems = [];
  page.on('pageerror', (error) => problems.push(error.message));
  page.on('console', (message) => { if (message.type() === 'error') problems.push(message.text()); });
  try {
    const [capResponse] = await Promise.all([
      page.waitForResponse((reply) => reply.url().endsWith('/api/capabilities')), page.goto(url),
    ]);
    const cap = await capResponse.json();
    const cuda = process.env.RADIO_TEST_RT === '1';
    assert.equal(cap.version, '7.0.0');
    assert.equal(cap.cpu_ready, true);
    assert.equal(cap.rt_available, cuda);
    if (cuda) assert.match(cap.mitsuba_variant, /^cuda_/);
    await page.getByRole('status', { name: 'Backend capability' })
      .filter({ hasText: cuda ? 'CUDA RT mode' : 'CPU mode' }).waitFor();
    const viewport = page.locator('[data-testid="viewport"]');
    const scene = viewport.locator('canvas');
    await scene.waitFor();
    const first = await scene.elementHandle();
    await page.getByRole('button', { name: 'Top', exact: true }).click();
    await page.getByRole('button', { name: 'ISAC', exact: true }).click();
    await scene.waitFor({ state: 'hidden' });
    const [routeResponse] = await Promise.all([
      page.waitForResponse((reply) => reply.url().endsWith('/api/isac/ofdm/road/trajectory')),
      page.getByRole('button', { name: 'Road sensing', exact: true }).click(),
    ]);
    const trajectory = await routeResponse.json();
    assert.equal(trajectory.mode, 'analytic');
    assert.equal(trajectory.samples.length, 23);
    assert.equal(trajectory.samples[10].zero_doppler_blind, true);
    assert.equal(trajectory.samples[15].vehicle.intersected_building, 9);
    await scene.waitFor();
    assert.equal(await first.evaluate((element) => element === document.querySelector('[data-testid="viewport"] canvas')), true);
    assert.equal(await page.getByRole('button', { name: 'Top', exact: true }).getAttribute('aria-pressed'), 'true');
    const summary = page.getByRole('region', { name: 'Road trajectory summary' });
    await summary.getByRole('button', { name: /^Sample 11,/ }).click();
    await summary.getByText(/Zero-Doppler blind bin/).waitFor();
    await summary.getByRole('button', { name: /^Sample 16,/ }).click();
    await page.getByText('Blocked line of sight', { exact: true }).waitFor();
    await page.getByRole('button', { name: 'Play route' }).click();
    const label = page.getByTestId('road-sample-label');
    await label.filter({ hasText: 'Sample 17 / 23' }).waitFor();
    await page.getByRole('button', { name: 'Pause route' }).click();
    assert.match(await label.innerText(), /Sample 17 \/ 23/);
    await page.getByRole('button', { name: 'Route start' }).click();
    assert.match(await label.innerText(), /Sample 1 \/ 23/);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 390);
    await page.screenshot({ path: 'test-results/v7-road-playback-mobile.png', fullPage: true });

    await page.getByRole('button', { name: 'Single-target baseline' }).click();
    const processing = page.getByRole('region', { name: 'Simulation setup' });
    await processing.getByText('Signal processing', { exact: true }).click();
    await processing.getByLabel('Window function').selectOption('hann');
    await processing.getByLabel('CFAR mode').selectOption('os');
    await processing.getByLabel('Sub-bin interpolation').check();
    const [sensingResponse] = await Promise.all([
      page.waitForResponse((reply) => reply.url().endsWith('/api/isac/ofdm')),
      page.getByRole('button', { name: 'Run OFDM simulation' }).click(),
    ]);
    const spectrum = await sensingResponse.json();
    assert.equal(spectrum.cfar.mode, 'os');
    assert.ok(spectrum.peak.interpolated);
    const heatmap = page.getByRole('img', { name: /Range–Doppler heatmap/ });
    const { range_index: x, velocity_index: y } = spectrum.peak;
    const box = await heatmap.boundingBox();
    const width = spectrum.range_m.length;
    const height = spectrum.velocity_m_s.length;
    await heatmap.hover({ position: { x: (x + 0.5) * box.width / width, y: (height - y - 0.5) * box.height / height } });
    const readout = page.getByLabel('Spectrum cell');
    assert.equal(await readout.innerText(), `${spectrum.range_m[x]} m · ${spectrum.velocity_m_s[y]} m/s · 0 dB`);
    assert.equal(await page.locator('.spectrum-cursor').count(), 1);
    await heatmap.press('ArrowRight');
    assert.match(await readout.innerText(), new RegExp(`^${spectrum.range_m[x + 1]} m`));
    await page.getByLabel('Color floor').selectOption('-60');
    await page.getByText('≤ -60 dB', { exact: true }).waitFor();
    const [png] = await Promise.all([
      page.waitForEvent('download'), page.getByRole('button', { name: 'Export spectrum PNG' }).click(),
    ]);
    const bytes = await readFile(await png.path());
    assert.equal(png.suggestedFilename(), 'radiotwin-range-doppler.png');
    assert.equal(bytes.subarray(0, 8).toString('hex'), '89504e470d0a1a0a');
    assert.equal(bytes.readUInt32BE(16), 1024);
    assert.equal(bytes.readUInt32BE(20), 630);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 390);
    await page.screenshot({ path: 'test-results/v7-spectrum-mobile.png', fullPage: true });
    assert.deepEqual(problems, []);
  } finally {
    await page.close();
  }
});

test('ISAC computes and exports a live range–Doppler spectrum', async () => {
  const page = await browser.newPage({ viewport: { width: 1440, height: 960 } });
  const problems = [];
  page.on('pageerror', (error) => problems.push(error.message));
  try {
    await page.goto(`${url}?mode=isac`);
    await page.getByRole('heading', { name: 'OFDM sensing' }).waitFor();
    const solve = page.getByRole('button', { name: 'Run OFDM simulation' });
    const [response] = await Promise.all([
      page.waitForResponse((request) => request.url().endsWith('/api/isac/ofdm')),
      solve.click(),
    ]);
    assert.equal(response.status(), 200);
    const result = await response.json();
    assert.equal(result.mode, 'analytic');
    assert.equal(result.configuration.range_m, 80);
    assert.equal(result.configuration.velocity_m_s, -12);
    assert.equal(result.relative_power_db[result.peak.velocity_index][result.peak.range_index], 0);
    const table = page.getByRole('table', { name: 'OFDM target and estimate' });
    const rows = table.getByRole('row');
    const rangeBin = 299792458 / (2 * 128 * 120000);
    const speedBin = 299792458 / (2 * 24e9 * 256 * (1.25 / 120000));
    assert.deepEqual(await rows.nth(1).getByRole('cell').allInnerTexts(),
      [80, 8 * rangeBin, 8 * rangeBin - 80, rangeBin].map((value) => value.toFixed(2)));
    assert.deepEqual(await rows.nth(2).getByRole('cell').allInnerTexts(),
      [-12, -5 * speedBin, -5 * speedBin + 12, speedBin].map((value) => value.toFixed(2)));
    const canvas = page.getByRole('img', { name: /Range–Doppler heatmap/ });
    assert.ok(await canvas.evaluate((element, peak) => {
      const context = element.getContext('2d');
      const brightest = context.getImageData(peak.range_index, element.height - 1 - peak.velocity_index, 1, 1).data;
      const corner = context.getImageData(0, 0, 1, 1).data;
      return brightest[3] === 255 && brightest[0] > corner[0] && brightest[1] > corner[1];
    }, result.peak));
    await page.screenshot({ path: 'test-results/isac-desktop.png', fullPage: true });

    const [download] = await Promise.all([
      page.waitForEvent('download'),
      page.getByRole('button', { name: 'Export OFDM JSON' }).click(),
    ]);
    assert.deepEqual(JSON.parse(await readFile(await download.path(), 'utf8')), result);

    const range = page.getByRole('spinbutton', { name: 'Target range (m)' });
    await range.fill('251');
    await table.waitFor({ state: 'hidden' });
    assert.equal(await range.evaluate((element) => element.validity.rangeOverflow), true);
    await page.getByText('Inputs changed', { exact: true }).waitFor();
    const rejected = await page.request.post(`${url}api/isac/ofdm`, {
      data: { ...result.configuration, range_m: 251 },
    });
    assert.equal(rejected.status(), 422);
    assert.match((await rejected.json()).detail, /Target range/);
    await range.fill('120');
    await page.getByRole('combobox', { name: 'OFDM symbols' }).selectOption('128');
    await page.route('**/api/isac/ofdm', (route) => route.fulfill({ status: 500 }), { times: 1 });
    await solve.click();
    await page.getByRole('alert').filter({ hasText: 'Could not run the OFDM simulation' }).waitFor();
    await solve.click();
    await table.waitFor();
    assert.deepEqual(await rows.nth(1).getByRole('cell').allInnerTexts(),
      [120, 12 * rangeBin, 12 * rangeBin - 120, rangeBin].map((value) => value.toFixed(2)));
    assert.equal(await rows.nth(2).getByRole('cell').last().innerText(), (2 * speedBin).toFixed(2));
    await page.setViewportSize({ width: 390, height: 844 });
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 390);
    await page.screenshot({ path: 'test-results/isac-mobile.png', fullPage: true });
    assert.deepEqual(problems, []);
  } finally {
    await page.close();
  }
});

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
    assert.ok(await page.locator('.canvas-host canvas').evaluate((canvas) =>
      canvas.getContext('webgl2') instanceof WebGL2RenderingContext
      && canvas.width > 0 && canvas.height > 0));
    await page.getByText('Calculated', { exact: true }).waitFor();
    await page.screenshot({ path: 'test-results/workstation-desktop.png', fullPage: true });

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
    const canvas = page.locator('.canvas-host canvas');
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
    await page.getByText('Calculated', { exact: true }).waitFor();
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 390);
    assert.equal(await page.getByText('Pinch to zoom', { exact: false }).isVisible(), true);
    await page.screenshot({ path: 'test-results/workstation-mobile.png', fullPage: true });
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
    await page.getByRole('img', { name: /Received power heatmap/ }).waitFor();
  } finally {
    await page.close();
  }
});

const baseline = {
  tx: { x: 0, y: 0, z: 0 },
  rx: { x: 48, y: 64, z: 60 },
  frequency_hz: 3e9,
  tx_power_dbm: 30,
};

async function propagation(body) {
  return fetch(new URL('/api/propagation', url), {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body,
  });
}

test('propagation API returns the baseline and rejects invalid inputs', async () => {
  const response = await propagation(JSON.stringify(baseline));
  assert.equal(response.status, 200);
  const { link, coverage } = await response.json();
  assert.equal(link.distance_m, 100);
  assert.equal(link.fspl_db.toFixed(2), '81.99');
  assert.equal(link.received_power_dbm.toFixed(2), '-51.99');
  assert.equal(link.delay_ns.toFixed(2), '333.56');
  assert.equal(coverage.height_m, 60);
  assert.equal(coverage.half_extent_m, 72);
  assert.equal(coverage.cell_size_m, 3);
  assert.equal(coverage.received_power_dbm.length, 48);
  assert.ok(coverage.received_power_dbm.every((row) =>
    row.length === 48 && row.every(Number.isFinite)));

  for (const body of [
    JSON.stringify({ ...baseline, rx: baseline.tx }),
    JSON.stringify({ ...baseline, rx: { ...baseline.rx, z: 61 } }),
    JSON.stringify({ ...baseline, frequency_hz: -1 }),
    JSON.stringify({ ...baseline, tx_power_dbm: true }),
    JSON.stringify(baseline).replace('3000000000', '1e309'),
    '{',
  ]) {
    const rejected = await propagation(body);
    assert.equal(rejected.status, 422, body);
    assert.equal(typeof (await rejected.json()).detail, 'string');
  }
});

test('workstation recalculates link and coverage from the live API', async () => {
  const page = await browser.newPage({ viewport: { width: 1440, height: 960 } });
  const status = page.getByRole('status', { name: 'Propagation status' });
  const results = page.getByRole('region', { name: 'Propagation results' });
  const map = page.getByRole('img', { name: /Received power heatmap/ });
  const delay = page.getByTestId('delay_ns');
  const power = page.getByRole('spinbutton', { name: 'Transmit power (dBm)' });
  const frequency = page.getByRole('spinbutton', { name: 'Carrier frequency (GHz)' });
  const apiURL = '**/api/propagation';

  async function enterPosition({ x, y, z }) {
    await page.getByRole('spinbutton', { name: 'X coordinate (m)' }).fill(String(x));
    await page.getByRole('spinbutton', { name: 'Y coordinate (m)' }).fill(String(y));
    await page.getByRole('spinbutton', { name: 'Z coordinate (m)' }).fill(String(z));
    await page.getByRole('button', { name: 'Apply position' }).click();
  }

  async function readCell() {
    return map.evaluate((canvas) =>
      Array.from(canvas.getContext('2d').getImageData(0, 0, 1, 1).data));
  }

  try {
    await openScene(page);
    await status.filter({ hasText: /^Calculated$/ }).waitFor();
    await enterPosition(baseline.tx);
    await page.getByRole('button', { name: /RX-01 Street receiver/ }).click();
    await enterPosition(baseline.rx);
    await results.getByText('333.56 ns', { exact: true }).waitFor();
    const { link } = await (await propagation(JSON.stringify(baseline))).json();
    assert.equal(await page.getByTestId('distance_m').innerText(), `${link.distance_m.toFixed(2)} m`);
    assert.equal(await page.getByTestId('fspl_db').innerText(), `${link.fspl_db.toFixed(2)} dB`);
    assert.equal(await delay.innerText(), `${link.delay_ns.toFixed(2)} ns`);
    assert.equal(await page.getByTestId('received_power_dbm').innerText(), `${link.received_power_dbm.toFixed(2)} dBm`);
    assert.equal(await map.getAttribute('width'), '48');
    assert.equal(await map.getAttribute('height'), '48');
    assert.match(await map.getAttribute('aria-label'), /at 60 m/);
    const firstColor = await readCell();
    assert.equal(firstColor[3], 255);

    await power.fill('40');
    await results.getByText('-41.99 dBm', { exact: true }).waitFor();
    assert.notDeepEqual(await readCell(), firstColor);
    await frequency.fill('6');
    await results.getByText('88.01 dB', { exact: true }).waitFor();
    await frequency.fill('0');
    await status.filter({ hasText: /^Check inputs$/ }).waitFor();
    assert.equal(await map.count(), 0);
    await frequency.fill('3');
    await enterPosition(baseline.tx);
    await results.getByRole('alert').filter({ hasText: 'TX and RX must be at least 1 m apart.' }).waitFor();
    assert.equal(await map.count(), 0);

    await page.route(apiURL, (route) => route.abort());
    await page.getByRole('button', { name: 'Reset scene' }).click();
    await status.filter({ hasText: /^API unavailable$/ }).waitFor();
    assert.equal(await map.count(), 0);
    await page.unroute(apiURL);
    await results.getByRole('button', { name: 'Retry calculation' }).click();
    await status.filter({ hasText: /^Calculated$/ }).waitFor();
    assert.match(await map.getAttribute('aria-label'), /at 2 m/);
    assert.equal(await power.inputValue(), '30');
  } finally {
    await page.close();
  }
});

test('ray tracing connects the real engine, 3D paths, CIR, coverage and export', {
  skip: process.env.RADIO_TEST_RT !== '1', timeout: 90000,
}, async () => {
  const page = await browser.newPage({ viewport: { width: 1440, height: 960 } });
  const pane = page.getByRole('region', { name: 'Ray tracing results' });
  const status = page.getByRole('status', { name: 'Ray tracing status' });
  const trace = pane.getByRole('button', { name: 'Trace paths' });
  const canvas = page.locator('.canvas-host canvas');
  const table = pane.getByRole('table', { name: 'Channel impulse response paths' });
  const problems = [];
  page.on('pageerror', (error) => problems.push(error.message));

  async function runTrace() {
    const response = page.waitForResponse((r) => r.url().endsWith('/api/ray-tracing'), { timeout: 65000 });
    await trace.click();
    const result = await response;
    assert.equal(result.status(), 200, await result.text());
    await status.filter({ hasText: /^Calculated$/ }).waitFor();
    return result.json();
  }

  try {
    await openScene(page);
    await page.getByRole('button', { name: 'Ray tracing', exact: true }).click();
    const before = await canvas.screenshot();
    const result = await runTrace();
    assert.match(result.engine, /^Sionna RT 2\.2\.1$/);
    assert.ok(result.paths.some((path) => path.kind === 'Direct'));
    assert.ok(result.paths.some((path) => path.kind === 'Reflection'));
    const rows = table.locator('tbody tr');
    assert.equal(await rows.count(), result.paths.length);
    for (const [index, path] of result.paths.entries()) {
      assert.deepEqual(path.vertices_m[0], [-30, -12, 18]);
      assert.deepEqual(path.vertices_m.at(-1), [3, 4, 2]);
      assert.deepEqual(await rows.nth(index).locator('td').allTextContents(), [
        path.delay_ns.toFixed(2), path.gain_db.toFixed(2), path.cir_real.toExponential(3), path.cir_imag.toExponential(3),
      ]);
    }
    await page.getByLabel('Path legend').waitFor();
    assert.notDeepEqual(await canvas.screenshot(), before);
    const map = pane.getByRole('img', { name: /Received power heatmap at 2 m/ });
    assert.equal(await map.getAttribute('width'), '48');
    const colors = await map.evaluate((cell) =>
      cell.getContext('2d').getImageData(0, 0, cell.width, cell.height).data.filter((_, index) => index % 4 === 3));
    assert.equal(Object.values(colors).filter((value) => value === 255).length,
      result.coverage.received_power_dbm.flat().filter((value) => value !== null).length);

    const downloadEvent = page.waitForEvent('download');
    await pane.getByRole('button', { name: 'Download JSON' }).click();
    const download = await downloadEvent;
    const exported = JSON.parse(await readFile(await download.path(), 'utf8'));
    assert.deepEqual(exported.result, result);
    assert.equal(exported.inputs.frequency_hz, 3e9);
    await page.screenshot({ path: 'test-results/workstation-v0.3.png', fullPage: true });
    await page.setViewportSize({ width: 390, height: 844 });
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 390);
    await page.screenshot({ path: 'test-results/workstation-v0.3-mobile.png', fullPage: true });
    await page.setViewportSize({ width: 1440, height: 960 });

    await pane.getByLabel('TX antenna').selectOption('dipole');
    await status.filter({ hasText: /^Parameters changed$/ }).waitFor();
    assert.equal(await page.getByLabel('Path legend').count(), 0);
    assert.equal(await table.count(), 0);
    const dipole = await runTrace();
    assert.notEqual(dipole.paths[0].gain_db, result.paths[0].gain_db);

    await page.getByRole('button', { name: /RX-01 Street receiver/ }).click();
    await page.getByRole('spinbutton', { name: 'X coordinate (m)' }).fill('-58');
    await page.getByRole('spinbutton', { name: 'Y coordinate (m)' }).fill('48');
    await page.getByRole('button', { name: 'Apply position' }).click();
    await trace.click();
    await pane.getByText('RX must be outside the buildings.').waitFor();
    assert.equal(await table.count(), 0);
    await page.getByRole('button', { name: 'Free space', exact: true }).click();
    await page.getByRole('region', { name: 'Propagation results' }).getByText('Calculated', { exact: true }).waitFor();
    assert.deepEqual(problems, []);
  } finally {
    await page.close();
  }
});

test('traffic replays sampled Sionna links and tracks the building shadow', {
  skip: process.env.RADIO_TEST_RT !== '1', timeout: 90000,
}, async () => {
  const page = await browser.newPage({ viewport: { width: 1440, height: 960 } });
  const pane = page.getByRole('region', { name: 'Traffic trajectory' });
  const status = pane.getByRole('status', { name: 'Traffic status' });
  const trace = pane.getByRole('button', { name: 'Trace route', exact: true });
  const slider = pane.getByRole('slider', { name: 'Route sample' });
  const time = pane.getByTestId('traffic-time');
  const marker = page.getByRole('button', { name: 'Select RX-01 in viewport' });
  const problems = [];
  page.on('pageerror', (error) => problems.push(error.message));

  async function runTrace() {
    const responseEvent = page.waitForResponse((response) => response.url().endsWith('/api/traffic/trace'),
      { timeout: 65000 });
    await trace.click();
    const response = await responseEvent;
    assert.equal(response.status(), 200, await response.text());
    await status.filter({ hasText: /^Calculated$/ }).waitFor();
    return response.json();
  }

  try {
    await openScene(page);
    await page.getByRole('button', { name: 'Traffic', exact: true }).click();
    await page.getByText('Vehicle route', { exact: true }).waitFor();
    const result = await runTrace();
    assert.equal(result.route.id, 'urban-eastbound');
    assert.deepEqual(result.configuration.tx, { x: -7, y: 35, z: 13 });
    assert.equal(result.samples.length, 23);
    assert.deepEqual(result.samples[0].position_m, [-66, 3, 2]);
    assert.deepEqual(result.samples.at(-1).position_m, [66, 3, 2]);
    assert.equal(result.samples.at(-1).time_s, 13.2);
    assert.equal(await pane.getByTestId('traffic-link-state').textContent(), 'No modeled path');
    assert.equal(await pane.getByTestId('traffic-first_arrival_ns').textContent(), '—');
    assert.equal(await pane.getByRole('img').count(), 2);
    const startMarker = await marker.getAttribute('style');

    await pane.getByRole('button', { name: 'Play route' }).click();
    await time.filter({ hasText: /^0\.6 s · 6 m$/ }).waitFor();
    await pane.getByRole('button', { name: 'Pause route' }).click();
    await page.waitForFunction((style) =>
      document.querySelector('[aria-label="Select RX-01 in viewport"]').getAttribute('style') !== style, startMarker);

    await slider.fill('14');
    await time.filter({ hasText: /^8\.4 s · 84 m$/ }).waitFor();
    assert.equal(await pane.getByTestId('traffic-position').textContent(), '18.0, 3.0, 2.0');
    assert.equal(await pane.getByTestId('traffic-link-state').textContent(), 'Direct');
    assert.equal(result.samples[14].has_los, true);
    await slider.press('ArrowRight');
    await time.filter({ hasText: /^9\.0 s · 90 m$/ }).waitFor();
    const blocked = result.samples[15];
    assert.equal(blocked.has_los, false);
    assert.equal(await pane.getByTestId('traffic-position').textContent(), '24.0, 3.0, 2.0');
    assert.equal(await pane.getByTestId('traffic-link-state').textContent(), 'Reflected only');
    assert.equal(await pane.getByTestId('traffic-first_arrival_ns').textContent(), blocked.first_arrival_ns.toFixed(2));
    assert.equal(await pane.getByTestId('traffic-incoherent_power_dbm').textContent(), blocked.incoherent_power_dbm.toFixed(2));
    assert.match(await pane.getByTestId('traffic-transition').textContent(), /9\.0 s.*X = 24 m/s);
    await page.getByRole('button', { name: /RX-01 Vehicle receiver/ }).click();
    assert.equal(await page.getByTestId('inspector-x').innerText(), '24 m');
    assert.equal(await page.getByRole('spinbutton', { name: 'X coordinate (m)' }).count(), 0);
    await pane.getByText('View all 23 samples').click();
    const table = pane.getByRole('table', { name: 'Route sample data' });
    assert.equal(await table.locator('tbody tr').count(), 23);
    assert.equal(await table.locator('tbody tr').nth(15).locator('td').last().innerText(), blocked.first_arrival_ns.toFixed(2));
    await pane.getByText('View all 23 samples').click();
    await page.getByRole('button', { name: 'Top', exact: true }).click();
    await page.screenshot({ path: 'test-results/workstation-v0.4.png', fullPage: true });
    await page.setViewportSize({ width: 390, height: 844 });
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 390);
    await page.screenshot({ path: 'test-results/workstation-v0.4-mobile.png', fullPage: true });
    await page.setViewportSize({ width: 1440, height: 960 });

    await slider.press('End');
    await time.filter({ hasText: /^13\.2 s · 132 m$/ }).waitFor();
    await pane.getByRole('button', { name: 'Play route' }).click();
    await time.filter({ hasText: /^0\.0 s · 0 m$/ }).waitFor();
    await pane.getByRole('button', { name: 'Pause route' }).click();

    await page.getByRole('spinbutton', { name: 'Transmit power (dBm)' }).fill('40');
    await status.filter({ hasText: /^Parameters changed$/ }).waitFor();
    assert.equal(await slider.count(), 0);
    const stronger = await runTrace();
    assert.equal(await slider.inputValue(), '0');
    assert.ok(Math.abs(stronger.samples[15].incoherent_power_dbm - blocked.incoherent_power_dbm - 10) < 0.02);
    await page.getByRole('button', { name: 'Ray tracing', exact: true }).click();
    assert.equal(await page.getByTestId('inspector-x').innerText(), '3 m');
    assert.deepEqual(problems, []);
  } finally {
    await page.close();
  }
});

test('experiments sweep both axes, export consistent data and rerun a loaded configuration', {
  skip: process.env.RADIO_TEST_RT !== '1', timeout: 90000,
}, async () => {
  const page = await browser.newPage({ viewport: { width: 1440, height: 960 } });
  const pane = page.getByRole('region', { name: 'Link experiment' });
  const status = pane.getByRole('status', { name: 'Experiment status' });
  const run = pane.getByRole('button', { name: 'Run scan' });
  const requests = [];
  const problems = [];
  page.on('pageerror', (error) => problems.push(error.message));
  page.on('request', (request) => {
    if (request.url().endsWith('/api/experiments/link')) requests.push(request.postDataJSON());
  });

  async function download(name) {
    const [event] = await Promise.all([page.waitForEvent('download'), pane.getByRole('button', { name }).click()]);
    return readFile(await event.path(), 'utf8');
  }

  async function calculate() {
    await run.click();
    await status.filter({ hasText: /^(Calculated|Check experiment)$/ }).waitFor({ timeout: 65000 });
    assert.equal(await status.innerText(), 'Calculated', await pane.getByRole('alert').allInnerTexts());
    const result = JSON.parse(await download('Export result JSON'));
    const table = pane.getByRole('table', { name: 'Experiment data' });
    assert.equal(await table.locator('tbody tr').count(), result.points.length);
    const power = await table.locator('tbody tr').first().locator('td').nth(1).innerText();
    assert.ok(Math.abs(Number(power) - result.points[0].incoherent_power_dbm) < 0.00001);
    assert.equal(await pane.getByRole('img').count(), 2);
    return result;
  }

  try {
    await openScene(page);
    await page.getByRole('button', { name: 'Experiments', exact: true }).click();
    const count = pane.getByRole('spinbutton', { name: 'Points' });
    await count.fill('13');
    assert.ok(await run.isDisabled());
    await count.fill('4');
    const configText = await download('Save configuration');
    const frequency = await calculate();
    assert.deepEqual(frequency.configuration, JSON.parse(configText));
    assert.deepEqual(requests.map((request) => request.frequency_hz), [3e9, 4e9, 5e9, 6e9]);
    assert.ok(requests.every((request) => request.tx.z === 18));
    assert.equal(frequency.mode, 'ray_traced');
    assert.ok(Math.abs(frequency.points[0].incoherent_power_dbm - frequency.points.at(-1).incoherent_power_dbm - 6.021) < 0.02);
    const csv = (await download('Export result CSV')).trim().split('\r\n');
    assert.equal(csv.length, 5);
    assert.match(csv[0], /frequency_hz,tx_power_dbm.*incoherent_power_dbm,first_arrival_ns/);
    assert.equal(Number(csv[1].split(',')[13]), frequency.points[0].incoherent_power_dbm);
    await page.screenshot({ path: 'test-results/workstation-v0.5.png', fullPage: true });
    await page.setViewportSize({ width: 390, height: 844 });
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 390);
    await page.screenshot({ path: 'test-results/workstation-v0.5-mobile.png', fullPage: true });
    await page.setViewportSize({ width: 1440, height: 960 });

    await pane.getByRole('combobox', { name: 'Scan parameter' }).selectOption('tx_height_m');
    await status.filter({ hasText: 'Parameters changed' }).waitFor();
    assert.equal(await pane.getByRole('button', { name: 'Export result JSON' }).count(), 0);
    const height = await calculate();
    assert.deepEqual(requests.slice(4).map((request) => request.tx.z), [12, 16, 20, 24]);
    assert.ok(requests.slice(4).every((request) => request.frequency_hz === 3e9));
    assert.ok(height.points[0].paths[0].delay_ns < height.points.at(-1).paths[0].delay_ns);

    const input = pane.getByLabel('Load configuration');
    await input.setInputFiles({ name: 'bad.json', mimeType: 'application/json', buffer: Buffer.from('{}') });
    await pane.getByRole('alert').filter({ hasText: 'Choose a valid' }).waitFor();
    await page.getByRole('spinbutton', { name: 'X coordinate (m)' }).fill('-31');
    await page.getByRole('button', { name: 'Apply position' }).click();
    await input.setInputFiles({ name: 'saved.json', mimeType: 'application/json', buffer: Buffer.from(configText) });
    await pane.getByText('Configuration loaded.').waitFor();
    assert.equal(await page.getByRole('spinbutton', { name: 'X coordinate (m)' }).inputValue(), '-30');
    const repeated = await calculate();
    assert.notEqual(repeated.id, frequency.id);
    assert.deepEqual(repeated.configuration, frequency.configuration);
    repeated.points.forEach((point, index) => {
      assert.equal(point.value, frequency.points[index].value);
      assert.ok(Math.abs(point.incoherent_power_dbm - frequency.points[index].incoherent_power_dbm) < 0.02);
    });
    const beforeCancel = requests.length;
    let confirmInterception;
    const intercepted = new Promise((resolve) => { confirmInterception = resolve; });
    const delaySecondPoint = async (intercept) => {
      if (intercept.request().postDataJSON().frequency_hz !== 4e9) return intercept.continue();
      confirmInterception(intercept);
    };
    const endpoint = '**/api/experiments/link';
    await page.route(endpoint, delaySecondPoint);
    let heldRequest;
    try {
      await Promise.all([
        page.waitForRequest((request) => request.url().endsWith('/api/experiments/link')
          && request.postDataJSON().frequency_hz === 4e9),
        run.click(),
      ]);
      heldRequest = await intercepted;
      await status.filter({ hasText: 'Calculated 1 / 4' }).waitFor();
      await pane.getByRole('button', { name: 'Cancel scan' }).click();
      await pane.getByText('Scan canceled after 1 / 4 points.', { exact: true }).waitFor();
      assert.equal(await run.isEnabled(), true);
      assert.equal(await pane.getByRole('button', { name: 'Export result JSON' }).count(), 0);
      assert.equal(requests.length - beforeCancel, 2);
    } finally {
      await heldRequest?.abort().catch(() => {});
      await page.unroute(endpoint, delaySecondPoint);
    }
    assert.equal((await calculate()).points.length, 4);
    await page.getByRole('spinbutton', { name: 'X coordinate (m)' }).fill('-57');
    await page.getByRole('spinbutton', { name: 'Y coordinate (m)' }).fill('-20');
    await page.getByRole('spinbutton', { name: 'Z coordinate (m)' }).fill('2');
    await page.getByRole('button', { name: 'Apply position' }).click();
    await run.click();
    await pane.getByRole('alert').filter({ hasText: 'Point 1 of 4 failed. TX must be outside the buildings.' }).waitFor();
    assert.equal(await pane.getByRole('table').count(), 0);
    await page.getByRole('button', { name: 'Offline', exact: true }).click();
    await page.getByLabel('Open result JSON').setInputFiles({ name: 'live-export.json', mimeType: 'application/json',
      buffer: Buffer.from(JSON.stringify(frequency)) });
    await page.getByRole('status', { name: 'Record status' }).filter({ hasText: /^Precomputed$/ }).waitFor();
    assert.equal(await page.getByRole('table', { name: 'Experiment data' }).locator('tbody tr').count(), 4);
    assert.deepEqual(problems, []);
  } finally {
    await page.close();
  }
});

test('offline review reads genuine sweeps without API and rejects inconsistent files', async () => {
  const page = await browser.newPage({ viewport: { width: 1440, height: 960 } });
  const pane = page.getByRole('region', { name: 'Offline experiment review' });
  const status = pane.getByRole('status', { name: 'Record status' });
  const picker = pane.getByLabel('Open result JSON');
  const apiCalls = [];
  const problems = [];
  page.on('pageerror', (error) => problems.push(error.message));
  await page.route('**/api/**', (route) => {
    apiCalls.push(route.request().url());
    return route.abort();
  });

  async function open(data, name = 'record.json') {
    await picker.setInputFiles({ name, mimeType: 'application/json', buffer: Buffer.from(data) });
  }

  try {
    await page.goto(`${url}?mode=offline`);
    await status.filter({ hasText: /^No record loaded$/ }).waitFor();
    await page.context().setOffline(true);
    for (const name of ['height', 'frequency']) {
      const contents = await readFile(new URL(`../../docs/experiments/${name}.json`, import.meta.url), 'utf8');
      const record = JSON.parse(contents);
      await open(contents, `${name}.json`);
      await status.filter({ hasText: /^Precomputed$/ }).waitFor();
      await pane.getByText(record.id, { exact: false }).waitFor();
      await pane.getByText('ray_traced', { exact: true }).waitFor();
      assert.equal(await pane.getByRole('table').locator('tbody tr').count(), record.points.length);
      const firstRowPower = await pane.getByRole('table').locator('tbody tr').first().locator('td').nth(1).textContent();
      assert.ok(Math.abs(Number(firstRowPower) - record.points[0].incoherent_power_dbm) < 0.00001);
      assert.equal(await pane.getByRole('img').count(), 2);
    }
    await page.screenshot({ path: 'test-results/workstation-offline.png', fullPage: true });
    await page.setViewportSize({ width: 390, height: 844 });
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 390);
    const reference = JSON.parse(await readFile(new URL('../../docs/experiments/frequency.json', import.meta.url), 'utf8'));
    const changes = [
      (data) => { data.configuration.scene = 'somewhere-else'; },
      (data) => { data.schema_version = 2; },
      (data) => { data.points.reverse(); },
      (data) => { data.points[1].incoherent_power_dbm += 2; },
      (data) => { data.points[2].paths[0].delay_ns += 1; },
      (data) => { data.points[3].paths[0].vertices_m[0][0] += 1; },
    ];
    for (const change of changes) {
      const invalid = structuredClone(reference);
      change(invalid);
      await open(JSON.stringify(invalid));
      await pane.getByRole('alert').filter({ hasText: 'Incompatible or inconsistent' }).waitFor();
      assert.equal(await pane.getByRole('table').count(), 0);
    }
    await open('not JSON');
    await pane.getByRole('alert').filter({ hasText: 'This file is not valid JSON.' }).waitFor();
    await open(' '.repeat(1_048_577));
    await pane.getByRole('alert').filter({ hasText: 'smaller than 1 MiB' }).waitFor();
    assert.deepEqual(apiCalls, []);
    assert.deepEqual(problems, []);
  } finally {
    await page.close();
  }
});

test('offline review reads matched road results for all research scenes', async () => {
  await reviewRoadRecord('research-v2.0-road-joint.json', 'Historical West Oakland map');
  await reviewRoadRecord('research-v3.0-urban-joint.json', 'RadioTwin-6G procedural intersection');
  await reviewRoadRecord('research-v3.1-free-space-joint.json', 'Analytic free-space case');
  await reviewRoadRecord('research-v4.0-bern-joint.json', 'Mapped road corridor');
});

async function reviewRoadRecord(filename, sceneLabel) {
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
  const status = page.getByRole('status', { name: 'Record status' });
  const picker = page.getByLabel('Open result JSON');
  const document = await readFile(new URL(`../../docs/${filename}`, import.meta.url), 'utf8');
  const record = JSON.parse(document);
  const api = [];
  const problems = [];
  page.on('request', (request) => { if (request.url().includes('/api/')) api.push(request.url()); });
  page.on('pageerror', (error) => problems.push(error.message));
  const open = (data) => picker.setInputFiles({ name: 'road.json', mimeType: 'application/json', buffer: Buffer.from(data) });
  try {
    await page.goto(`${url}?mode=offline`);
    await status.waitFor();
    await page.context().setOffline(true);
    await open(document);
    await status.filter({ hasText: /^Precomputed$/ }).waitFor();
    await page.getByText(sceneLabel, { exact: false }).waitFor();
    const summary = page.getByRole('table', { name: 'Road site summary' });
    for (const [option, label] of [['baseline', 'Baseline site'], ['comparison', 'Comparison site']]) {
      const row = summary.getByRole('row', { name: new RegExp(label) });
      assert.ok((await row.innerText()).includes(`${record[option].covered}/${record[option].samples}`));
      assert.ok((await row.innerText()).includes(`${record[option].target_hits}/${record[option].target_trials}`));
      assert.equal(await row.locator('td').last().innerText(), record[option].total_outage_s.toFixed(2));
    }
    const map = page.locator('svg[aria-label="Road corridor ENU view"]');
    const chart = page.getByRole('img', { name: 'Road SNR comparison' });
    await map.waitFor();
    await chart.waitFor();
    assert.equal(await map.getByRole('button', { name: /^Road sample / }).count(), record.samples.length);
    const stationCount = record.configuration.stations_m?.length ?? 0;
    assert.equal(await map.locator('.road-map-station').count(), stationCount);
    assert.equal(await map.locator('.road-map-parked').count(), 1);
    for (const [option, label] of [['baseline', 'Baseline A'], ['comparison', 'Comparison B']]) {
      const commands = (await chart.locator(`path[aria-label="${label}"]`).getAttribute('d')).match(/[ML]/g) ?? [];
      const expected = record.samples.flatMap((row, i) => row[option].snr_db === null ? []
        : [i === 0 || record.samples[i - 1][option].snr_db === null ? 'M' : 'L']);
      assert.deepEqual(commands, expected);
    }
    const slider = page.getByRole('slider', { name: 'Road sample' });
    const cursor = chart.locator('.road-snr-cursor');
    const startCursor = await cursor.getAttribute('x1');
    await slider.press('End');
    await page.getByText(`Sample ${record.samples.length}/${record.samples.length}`, { exact: false }).waitFor();
    assert.match(await map.locator('[aria-current="step"]').getAttribute('aria-label'), new RegExp(`^Road sample ${record.samples.length} ·`));
    assert.notEqual(await cursor.getAttribute('x1'), startCursor);
    const sampleTable = page.getByRole('table', { name: 'Paired road sample' });
    assert.equal(await sampleTable.locator('tbody tr').count(), 4);
    assert.equal(await page.evaluate(() => window.document.documentElement.scrollWidth), 390);
    const screenshot = `research-${record.scene_id}-offline-mobile.png`;
    await page.screenshot({ path: `test-results/${screenshot}`, fullPage: true });
    const mapPicker = page.getByLabel('Open corridor map JSON');
    if (record.scene_id === 'osm-road-corridor') {
      const bern = fileURLToPath(new URL('../../examples/research-v4.0/bern/map.json', import.meta.url));
      const zurich = fileURLToPath(new URL('../../examples/research-v4.0/zurich-west/map.json', import.meta.url));
      const buildings = JSON.parse(await readFile(bern, 'utf8')).buildings;
      const polygons = map.locator('.road-map-building');
      const loadBern = async () => {
        await mapPicker.setInputFiles(bern);
        await page.getByText(`${buildings.length} building footprints verified`, { exact: false }).waitFor();
        assert.equal(await polygons.count(), buildings.length);
      };
      await page.setViewportSize({ width: 1440, height: 1000 });
      await loadBern();
      const clickSample = async (number) => {
        const dot = map.getByRole('button', { name: new RegExp(`^Road sample ${number} ·`) }).locator('.road-map-dot');
        await dot.scrollIntoViewIfNeeded();
        const { x, y, width, height } = await dot.boundingBox();
        await page.mouse.click(Math.round(x + width / 2), Math.round(y + height / 2));
        assert.equal(await slider.inputValue(), String(number - 1));
      };
      const sampleNumber = 6;
      await clickSample(sampleNumber);
      assert.notEqual(await cursor.getAttribute('x1'), startCursor);
      const selected = record.samples[sampleNumber - 1];
      const rows = sampleTable.locator('tbody tr');
      assert.equal(await rows.nth(0).locator('td').first().innerText(), selected.baseline.snr_db.toFixed(2));
      assert.equal(await rows.nth(2).locator('td').first().innerText(), selected.comparison.snr_db.toFixed(2));
      const focus = page.getByLabel('Site focus');
      for (const [key, marker] of [['comparison', 'B'], ['baseline', 'A']]) {
        await focus.selectOption(key);
        assert.equal(await map.locator('.road-map-station[data-active="true"]').getAttribute('aria-label'), `Station ${marker}`);
        assert.deepEqual(await map.locator('line title').allTextContents(), selected[key].sensing.targets.map((target, i) =>
          `${i === 0 ? 'Vehicle' : 'Parked target'} · ${target.direct_visible ? 'Direct visible' : 'Blocked'}`));
        assert.equal(await map.locator('.road-map-point[data-covered="true"]').count(), record[key].covered);
      }
      assert.equal(await page.evaluate(() => window.document.documentElement.scrollWidth), 1440);
      await page.screenshot({ path: 'test-results/road-joint-bern-overlay-desktop.png', fullPage: true });
      await slider.press('Home');
      await page.getByRole('button', { name: '3D scene' }).click();
      const canvas3d = page.locator('canvas[aria-label="3D OSM road corridor scene"]');
      await canvas3d.waitFor();
      await canvas3d.scrollIntoViewIfNeeded();
      const box3d = await canvas3d.boundingBox();
      assert.ok(box3d && box3d.width > 300 && box3d.height > 200);
      await page.screenshot({ path: 'test-results/road-joint-bern-3d-desktop.png', fullPage: true });

      // Count the two-vertex sightlines submitted by the renderer, independent of their color or occlusion.
      await canvas3d.evaluate((canvas) => {
        const gl = canvas.getContext('webgl2');
        const drawArrays = gl.drawArrays.bind(gl);
        canvas.dataset.sightlineDraws = '0';
        gl.drawArrays = (mode, first, count) => {
          if (mode === gl.LINE_STRIP && count === 2) canvas.dataset.sightlineDraws++;
          drawArrays(mode, first, count);
        };
      });
      await page.getByRole('group', { name: '3D corridor camera controls' }).getByRole('button', { name: 'Top' }).click();
      const sightlineDraws = () => canvas3d.evaluate((canvas) => new Promise((resolve) => {
        requestAnimationFrame(() => requestAnimationFrame(() => resolve(Number(canvas.dataset.sightlineDraws))));
      }));
      assert.ok(await sightlineDraws() >= 2, 'the sightlines are drawn in the Bern overview');
      await canvas3d.scrollIntoViewIfNeeded();
      const { x, y, width, height } = await canvas3d.boundingBox();
      // Pan the Bern overview to the far end of the route, then zoom to a small area around sample 37.
      await page.mouse.move(x + width / 2, y + height / 2);
      await page.mouse.down({ button: 'right' });
      await page.mouse.move(x + width / 2 - 0.35 * height, y + height / 2 - 0.05 * height);
      await page.mouse.up({ button: 'right' });
      await page.mouse.wheel(0, -5000);
      await sightlineDraws();
      await canvas3d.evaluate((canvas) => { canvas.dataset.sightlineDraws = '0'; });
      await slider.press('ArrowRight');
      assert.equal(await sightlineDraws(), 0, 'the early sightlines are outside the zoomed view');
      await slider.press('End');
      assert.equal(await slider.inputValue(), String(record.samples.length - 1));
      assert.ok(await sightlineDraws() > 0, 'the moved vehicle sightline is drawn in the zoomed view');

      await page.setViewportSize({ width: 390, height: 844 });
      assert.equal(await page.evaluate(() => window.document.documentElement.scrollWidth), 390);
      await page.getByRole('button', { name: '2D ENU' }).click();
      await map.waitFor();
      assert.equal(await page.evaluate(() => window.document.documentElement.scrollWidth), 390);
      await page.screenshot({ path: 'test-results/road-joint-bern-overlay-mobile.png', fullPage: true });
      await clickSample(24);

      await mapPicker.setInputFiles(zurich);
      await page.getByRole('alert').filter({ hasText: 'Map SHA-256 does not match' }).waitFor();
      assert.equal(await polygons.count(), 0);
      await mapPicker.setInputFiles({ name: 'invalid-map.json', mimeType: 'application/json', buffer: Buffer.from('{') });
      await page.getByRole('alert').filter({ hasText: 'This map file is not valid JSON' }).waitFor();
      assert.equal(await polygons.count(), 0);
      await loadBern();
      await open(await readFile(new URL('../../docs/research-v2.0-road-joint.json', import.meta.url), 'utf8'));
      await page.getByText('Historical West Oakland map', { exact: false }).waitFor();
      assert.equal(await polygons.count(), 0);
      assert.equal(await mapPicker.count(), 0);
      await open(document);
      await mapPicker.waitFor();
      assert.equal(await polygons.count(), 0);
      const wrongStations = structuredClone(record);
      wrongStations.configuration.stations_m[0][0]++;
      await open(JSON.stringify(wrongStations));
      await mapPicker.setInputFiles(bern);
      await page.getByRole('alert').filter({ hasText: 'Map stations do not match' }).waitFor();
      assert.equal(await polygons.count(), 0);
    } else {
      assert.equal(await mapPicker.count(), 0);
    }
    for (const mutate of [
      (data) => { data.schema_version = 2; },
      (data) => { data.axes = 'north,east,up in centimetres'; },
      (data) => { data.scene_id = data.scene_id === 'west-oakland-osm-2016' ? 'urban-eastbound' : 'west-oakland-osm-2016'; },
      (data) => { data.communication.carrier_hz = 3; },
      (data) => { data.communication.mode = data.communication.mode === 'analytic' ? 'ray_traced' : 'analytic'; },
      (data) => { data.comparison.target_hits++; },
      (data) => { delete data.samples[0].baseline.sensing.targets[0].range_m; },
    ]) {
      const invalid = structuredClone(record);
      mutate(invalid);
      await open(JSON.stringify(invalid));
      await status.filter({ hasText: /^Record rejected$/ }).waitFor();
      assert.equal(await page.getByRole('table', { name: 'Road site summary' }).count(), 0);
    }
    assert.deepEqual(api, []);
    assert.deepEqual(problems, []);
  } finally {
    await page.close();
  }
}
