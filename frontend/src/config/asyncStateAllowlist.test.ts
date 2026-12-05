import { describe, expect, it } from 'vitest';
import { readFileSync, readdirSync } from 'node:fs';
import { join, relative } from 'node:path';

const srcRoot = join(process.cwd(), 'src');
const silentCatch = /\.catch\(\(\)\s*=>\s*(?:\{\s*(?:\/\*.*?\*\/\s*)?(?:if\s*\([^)]*\)\s*)?set[A-Za-z0-9_]+\(\[\]\)\s*;?\s*\}|set[A-Za-z0-9_]+\(\[\]\)|null|\{\s*\})/gs;

function walk(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap(entry => {
    const full = join(dir, entry.name);
    return entry.isDirectory() ? walk(full) : [full];
  });
}

describe('async-state allowlist', () => {
  it('所有静默 catch 必须集中登记且未过期', () => {
    const allowlist = JSON.parse(readFileSync(join(srcRoot, 'config/async-state-allowlist.json'), 'utf8')) as {
      exceptions: Array<{ file: string; pattern: string; owner: string; reason: string; expires_at: string }>;
    };
    const registered = new Set(allowlist.exceptions.map(item => `${item.file}\n${item.pattern}`));
    const unregistered: string[] = [];

    for (const file of walk(srcRoot)) {
      if (!file.endsWith('.tsx') || file.endsWith('.test.tsx')) continue;
      const text = readFileSync(file, 'utf8');
      for (const match of text.matchAll(silentCatch)) {
        const rel = relative(srcRoot, file).replace(/\\/g, '/');
        const pattern = match[0].replace(/\s+/g, ' ').trim();
        if (!registered.has(`${rel}\n${pattern}`)) unregistered.push(`${rel}: ${pattern}`);
      }
    }

    expect(unregistered).toEqual([]);
    for (const item of allowlist.exceptions) {
      expect(item.owner).toBeTruthy();
      expect(item.reason).toBeTruthy();
      expect(item.expires_at >= '2026-12-05').toBe(true);
    }
  });
});
