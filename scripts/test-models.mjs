import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, copyFileSync, mkdirSync, writeFileSync, readdirSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

test('reject corrupt cache, corrupt download and unexpected files', t => {
  const dir = mkdtempSync(join(tmpdir(), 'models test '));
  t.after(() => rmSync(dir, {recursive: true, force: true}));
  const scripts = join(dir, 'scripts');
  const assets = join(dir, 'engine', 'assets');
  mkdirSync(scripts);
  mkdirSync(assets, {recursive:true});
  for (const file of ['models.mjs','models.json'])
    copyFileSync(new URL(file, import.meta.url), join(scripts,file));
  const run = (...args) => spawnSync(process.execPath, args, {cwd:dir, encoding:'utf8'});
  writeFileSync(join(dir, 'fake.mjs'), "globalThis.fetch = async () => new Response('wrong bytes');");
  assert.match(run('--import','./fake.mjs','scripts/models.mjs','download').stderr,/SHA-256 mismatch/);
  assert.deepEqual(readdirSync(assets), []);
  const names = ['en-ru-uk.tzf.gz','fa.tzf.gz','silero_vad.onnx.gz','tinyasr-relaxed.wasm','tinylid.bin.gz'];
  writeFileSync(join(assets,names[0]),'broken');
  for (const mode of ['verify','download'])
    assert.match(run('scripts/models.mjs',mode).stderr,/SHA-256 mismatch/);
  for (const name of names) copyFileSync(new URL('../engine/assets/'+name,import.meta.url),join(assets,name));
  writeFileSync(join(assets,'unrelated.gz'),'unwanted');
  const staged = run('scripts/models.mjs','stage','out');
  assert.equal(staged.status,0,staged.stderr);
  assert.deepEqual(readdirSync(join(dir,'out')).sort(),names);
});
