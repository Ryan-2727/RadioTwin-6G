import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFile } from 'node:fs/promises';
import { browser, url, openScene } from './workstation-fixture.mjs';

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
    await page.screenshot({ path: 'test-results/workstation-v7-rt-hero.png' });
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
