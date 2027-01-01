import { createHash, randomUUID } from 'node:crypto';
import { mkdir, readFile, rename, rm, writeFile } from 'node:fs/promises';
import { basename, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const { revision, assets } = JSON.parse(await readFile(new URL('models.json', import.meta.url)));
const root = fileURLToPath(new URL('../engine/assets/', import.meta.url));
const [mode, destination] = process.argv.slice(2);
if (!['download','verify','stage'].includes(mode) || (mode === 'stage') !== !!destination)
  throw Error('Usage: node scripts/models.mjs download | verify | stage DIRECTORY');

async function download(path) {
  const url = 'https://raw.githubusercontent.com/dkaraush/tinyasr/' + revision + '/' + path;
  for (let attempt = 1; ; attempt++) {
    try {
      const response = await fetch(url, {signal: AbortSignal.timeout(120000)});
      if (!response.ok) throw Error(url + ' returned ' + response.status);
      return Buffer.from(await response.arrayBuffer());
    } catch (error) {
      if (attempt >= 3) throw error;
      await new Promise(resolve => setTimeout(resolve, 1000 * attempt));
    }
  }
}

async function save(dir, name, bytes) {
  await mkdir(dir, { recursive: true });
  const temp = join(dir, name + '.' + randomUUID() + '.part');
  try {
    await writeFile(temp, bytes, { flag: 'wx' });
    await rename(temp, join(dir, name));
  } finally {
    await rm(temp, {force: true});
  }
}

for (const [path, expected] of Object.entries(assets)) {
  const name = basename(path);
  let bytes, fresh = false;
  try {
    bytes = await readFile(join(root, name));
  } catch (error) {
    if (mode !== 'download' || error.code !== 'ENOENT') throw error;
    bytes = await download(path);
    fresh = true;
  }
  if (createHash('sha256').update(bytes).digest('hex') !== expected)
    throw Error('SHA-256 mismatch for ' + name + '. Check the file and move it aside before downloading again.');
  if (fresh) await save(root, name, bytes);
  if (destination) await save(destination, name, bytes);
  console.log('Verified', name);
}
