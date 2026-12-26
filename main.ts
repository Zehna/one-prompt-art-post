// Deterministic POST.json validator and copier for 1 Prompt Art bounty (Node 22.18+, stdlib only).
// Reads MAKEFUN_BOT_DIR/POST.json (singular {"url": "..."}) and writes byte-identical bytes
// to MAKEFUN_OUTPUT_DIR/POST.json with zero network access and env_secrets: false.

import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const BOT_DIR = process.env.MAKEFUN_BOT_DIR ?? '/bot';
const OUTPUT_DIR = process.env.MAKEFUN_OUTPUT_DIR ?? '/output';
const MAX_BYTES = 16_384;
const STATUS_URL_RE = /^https:\/\/(?:(?:www|mobile)\.)?(?:x|twitter)\.com\/([A-Za-z0-9_]{1,15}|i\/web)\/status\/([0-9]+)(?:[?#].*)?$/;

function loadPostJson(path: string): Buffer {
  const bytes = readFileSync(path);
  if (bytes.byteLength === 0 || bytes.byteLength > MAX_BYTES) {
    throw new Error(`POST.json size out of bounds (${bytes.byteLength} bytes; max ${MAX_BYTES})`);
  }
  const parsed: unknown = JSON.parse(bytes.toString('utf8'));
  if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
    throw new Error('POST.json must be a JSON object with a "url" field');
  }
  const keys = Object.keys(parsed);
  if (keys.length !== 1 || keys[0] !== 'url') {
    throw new Error(`POST.json must contain only the "url" key, got: ${keys.join(', ')}`);
  }
  const url = (parsed as { url?: unknown }).url;
  if (typeof url !== 'string') {
    throw new Error('POST.json "url" must be a string');
  }
  const match = STATUS_URL_RE.exec(url.trim());
  if (!match) {
    throw new Error(`Invalid X status URL: ${url}`);
  }
  if (match[1].toLowerCase() === 'makefunai') {
    throw new Error(`POST.json must reference your own post, not @makefunai: ${url}`);
  }
  return bytes;
}

try {
  const bytes = loadPostJson(join(BOT_DIR, 'POST.json'));
  mkdirSync(OUTPUT_DIR, { recursive: true });
  writeFileSync(join(OUTPUT_DIR, 'POST.json'), bytes);
} catch (err: unknown) {
  console.error(`POST.json failed: ${err instanceof Error ? err.message : String(err)}`);
  process.exit(1);
}
