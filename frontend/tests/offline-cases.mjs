import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { browser, url } from './workstation-fixture.mjs';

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
