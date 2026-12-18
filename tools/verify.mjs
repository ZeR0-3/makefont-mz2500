// Extract the core from index.html and verify generated ROMs match the
// Python version's output (../out/*.ROM) byte for byte / by MD5.
// Usage: node verify.mjs [font.ttc]
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const html = readFileSync(join(here, 'index.html'), 'utf8');
const m = html.match(/\/\*CORE-BEGIN\*\/([\s\S]*?)\/\*CORE-END\*\//);
if (!m) { console.error('core not found in index.html'); process.exit(1); }
const MZFontGen = new Function(m[1] + '\nreturn MZFontGen;')();

const fontPath = process.argv[2] ||
  join(here, '..', '..', 'user', 'files', 'msgothic.ttc');
const buf = readFileSync(fontPath);
const buffer = buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength);

console.log('fonts:', MZFontGen.listFonts(buffer).join(', '));
const font = MZFontGen.parseFont(buffer, 0);
console.log('using:', font.name);
const res = MZFontGen.generate(font);
console.log('stats:', JSON.stringify({
  kanjiPlaced: res.stats.kanjiPlaced,
  kanjiMissing: res.stats.kanjiMissing.length,
  ankPlaced: res.stats.ankPlaced,
  ankMissing: res.stats.ankMissing,
  kanji2Placed: res.stats.kanji2Placed,
  fontMissing: res.stats.fontMissing,
}));

let ok = true;
for (const [name, bytes] of [['KANJI.ROM', res.kanji], ['FONT.ROM', res.font], ['KANJI2.ROM', res.kanji2]]) {
  const ref = readFileSync(join(here, '..', 'out', name));
  const md5 = createHash('md5').update(bytes).digest('hex');
  const refMd5 = createHash('md5').update(ref).digest('hex');
  const same = bytes.length === ref.length && Buffer.from(bytes).equals(ref);
  console.log(`${name}: ${bytes.length} bytes MD5 ${md5} (core md5 ${MZFontGen.md5(bytes)})`);
  console.log(`  python: ${ref.length} bytes MD5 ${refMd5} -> ${same ? 'MATCH' : 'DIFFER'}`);
  if (!same) {
    ok = false;
    let diff = 0, first = -1;
    for (let i = 0; i < Math.min(bytes.length, ref.length); i++)
      if (bytes[i] !== ref[i]) { diff++; if (first < 0) first = i; }
    console.log(`  differing bytes: ${diff}, first at 0x${first.toString(16)}`);
  }
}
process.exit(ok ? 0 : 1);
