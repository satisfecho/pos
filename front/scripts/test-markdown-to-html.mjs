#!/usr/bin/env node
/**
 * Smoke checks for marketing markdown → HTML (tables + ordered lists).
 * Run: node front/scripts/test-markdown-to-html.mjs
 */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import ts from 'typescript';

const __dirname = dirname(fileURLToPath(import.meta.url));
const srcPath = join(__dirname, '../src/app/shared/markdown-to-html.ts');
const source = readFileSync(srcPath, 'utf8');
const { outputText } = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 },
});
const dataUrl = 'data:text/javascript;base64,' + Buffer.from(outputText).toString('base64');
const { markdownToHtml } = await import(dataUrl);

function assert(cond, msg) {
  if (!cond) {
    console.error('FAIL:', msg);
    process.exit(1);
  }
}

const tableMd = `
## Quick decision table

| Question | Lean Satisfecho | Lean Odoo |
|----------|-----------------|-----------|
| Stock | Restaurant alerts | Company warehouses |
`;

const tableHtml = markdownToHtml(tableMd);
assert(tableHtml.includes('<table>'), 'expected <table>');
assert(tableHtml.includes('<th>'), 'expected <th>');
assert(tableHtml.includes('Restaurant alerts'), 'expected cell text');
assert(!tableHtml.includes('|----------'), 'separator row must not appear as text');

const olMd = `
## How to decide in one meeting

1. Write the top three pains.
2. Shortlist a hospitality POS.
3. Ask about ERP project cost.
`;

const olHtml = markdownToHtml(olMd);
assert(olHtml.includes('<ol>'), 'expected <ol>');
assert((olHtml.match(/<li>/g) || []).length === 3, 'expected 3 list items');
assert(!olHtml.includes('1. Write the top three pains. 2.'), 'ol must not collapse into one paragraph');

const h1Md = `# Title\n\nBody line.\n`;
const h1Html = markdownToHtml(h1Md);
assert(!h1Html.includes('<h1>'), 'H1 from md should be skipped');
assert(h1Html.includes('<p>Body line.</p>'), 'body paragraph kept');

console.log('markdown-to-html smoke: OK');
