import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { spawnSync } from 'node:child_process';

const ROOT = resolve(import.meta.dirname, '..');
const ENTRY = join(ROOT, 'main.ts');

function runCase(raw) {
  const tmp = mkdtempSync(join(tmpdir(), 'opa-'));
  try {
    const o1 = join(tmp, 'o1');
    const o2 = join(tmp, 'o2');
    writeFileSync(join(tmp, 'POST.json'), raw, 'utf8');
    const r1 = spawnSync(process.execPath, [ENTRY], { env: { ...process.env, MAKEFUN_BOT_DIR: tmp, MAKEFUN_OUTPUT_DIR: o1 }, encoding: 'utf8' });
    const r2 = spawnSync(process.execPath, [ENTRY], { env: { ...process.env, MAKEFUN_BOT_DIR: tmp, MAKEFUN_OUTPUT_DIR: o2 }, encoding: 'utf8' });
    let match = false;
    if (r1.status === 0 && r2.status === 0) {
      const h0 = createHash('sha256').update(readFileSync(join(tmp, 'POST.json'))).digest('hex');
      const h1 = createHash('sha256').update(readFileSync(join(o1, 'POST.json'))).digest('hex');
      const h2 = createHash('sha256').update(readFileSync(join(o2, 'POST.json'))).digest('hex');
      match = h0 === h1 && h1 === h2;
    }
    return { status: r1.status, stderr: r1.stderr, match };
  } finally {
    rmSync(tmp, { recursive: true, force: true });
  }
}

test('valid singular POST.json copies byte-identically across 2 runs', () => {
  const res = runCase('{"url": "https://x.com/example_user/status/2136500000000000001"}\n');
  assert.equal(res.status, 0);
  assert.equal(res.match, true);
});

test('rejects plural POSTS array shape, extra keys, and @makefunai URLs', () => {
  assert.notEqual(runCase('{"posts":["https://x.com/u/status/123"]}').status, 0);
  assert.notEqual(runCase('{"url":"https://x.com/u/status/123","extra":1}').status, 0);
  assert.notEqual(runCase('{"url":"https://x.com/makefunai/status/2134386836470653401"}').status, 0);
});

test('rejects non-https, non-digit status id, invalid json, and >16 KiB payload', () => {
  assert.notEqual(runCase('{"url":"http://x.com/u/status/123"}').status, 0);
  assert.notEqual(runCase('{"url":"https://x.com/u/status/abc"}').status, 0);
  assert.notEqual(runCase('{bad').status, 0);
  assert.notEqual(runCase(JSON.stringify({ url: 'https://x.com/u/status/1', pad: 'x'.repeat(17000) })).status, 0);
});
