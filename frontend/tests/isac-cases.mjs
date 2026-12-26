import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFile } from 'node:fs/promises';
import { browser, url } from './workstation-fixture.mjs';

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
