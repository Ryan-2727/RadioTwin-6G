import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { mkdir } from 'node:fs/promises';
import { after, before } from 'node:test';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';
import { preview } from 'vite';

let api;
let server;
export let browser;
export let url;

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

export async function openScene(page) {
  await page.goto(url);
  await page.locator('[data-ready="true"]').waitFor();
  await page.getByRole('button', { name: 'Select TX-01 in viewport' }).waitFor();
  await page.getByRole('button', { name: 'Select RX-01 in viewport' }).waitFor();
}

export function expectPressed(locator, expected) {
  return locator.and(locator.page().locator(`[aria-pressed="${expected}"]`)).waitFor();
}
