/**
 * Convert simple marketing/changelog markdown to safe HTML.
 * Supports h1-h3, paragraphs, ul/ol, GFM tables, **bold**, and [links](url).
 * Raw HTML in the source is escaped (not executed).
 */

const escape = (s: string) =>
  s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

function formatInline(raw: string): string {
  const bold: string[] = [];
  let content = raw.replace(/\*\*([^*]+)\*\*/g, (_, t) => {
    bold.push(t);
    return '\x01B' + (bold.length - 1) + '\x02';
  });
  const links: { t: string; u: string }[] = [];
  content = content.replace(/\[([^\]]+)\]\(([^)]+)\)/g, (_, t, u) => {
    links.push({ t, u });
    return '\x01L' + (links.length - 1) + '\x02';
  });
  content = escape(content);
  content = content.replace(/\x01B(\d+)\x02/g, (_, i) => '<strong>' + escape(bold[Number(i)]) + '</strong>');
  content = content.replace(/\x01L(\d+)\x02/g, (_, i) => {
    const { t, u } = links[Number(i)];
    return '<a href="' + escape(u) + '" target="_blank" rel="noopener noreferrer">' + escape(t) + '</a>';
  });
  return content;
}

function isTableSeparator(line: string): boolean {
  const cells = line
    .trim()
    .replace(/^\|/, '')
    .replace(/\|$/, '')
    .split('|')
    .map((c) => c.trim());
  if (!cells.length) return false;
  return cells.every((c) => /^:?-{3,}:?$/.test(c));
}

function splitTableRow(line: string): string[] {
  const trimmed = line.trim().replace(/^\|/, '').replace(/\|$/, '');
  return trimmed.split('|').map((c) => c.trim());
}

function renderTable(rows: string[][]): string {
  if (!rows.length) return '';
  const [header, ...body] = rows;
  let html = '<table><thead><tr>';
  for (const cell of header) {
    html += '<th>' + formatInline(cell) + '</th>';
  }
  html += '</tr></thead><tbody>';
  for (const row of body) {
    html += '<tr>';
    for (let i = 0; i < header.length; i++) {
      html += '<td>' + formatInline(row[i] ?? '') + '</td>';
    }
    html += '</tr>';
  }
  html += '</tbody></table>';
  return html;
}

export function markdownToHtml(md: string): string {
  const lines = md.split(/\r?\n/);
  let out = '';
  let inUl = false;
  let inOl = false;
  let para: string[] = [];
  let tableBuf: string[] = [];

  const flushPara = () => {
    if (!para.length) return;
    out += '<p>' + formatInline(para.join(' ')) + '</p>';
    para = [];
  };

  const closeLists = () => {
    if (inUl) {
      out += '</ul>';
      inUl = false;
    }
    if (inOl) {
      out += '</ol>';
      inOl = false;
    }
  };

  const flushTable = () => {
    if (!tableBuf.length) return;
    const parsed: string[][] = [];
    for (const row of tableBuf) {
      if (isTableSeparator(row)) continue;
      parsed.push(splitTableRow(row));
    }
    tableBuf = [];
    if (parsed.length) {
      out += renderTable(parsed);
    }
  };

  for (const line of lines) {
    const trimmed = line.trimEnd();
    const isTableLine = trimmed.trim().startsWith('|') && trimmed.includes('|', 1);

    if (isTableLine) {
      flushPara();
      closeLists();
      tableBuf.push(trimmed.trim());
      continue;
    }
    if (tableBuf.length) {
      flushTable();
    }

    if (/^#\s/.test(trimmed) && !/^##\s/.test(trimmed) && !/^###\s/.test(trimmed)) {
      // Page chrome already shows the title; skip duplicate H1 from the .md file.
      flushPara();
      closeLists();
      continue;
    }
    if (/^##\s/.test(trimmed)) {
      flushPara();
      closeLists();
      out += '<h2>' + escape(trimmed.replace(/^##\s+/, '').replace(/\*\*/g, '')) + '</h2>';
    } else if (/^###\s/.test(trimmed)) {
      flushPara();
      closeLists();
      out += '<h3>' + escape(trimmed.replace(/^###\s+/, '').replace(/\*\*/g, '')) + '</h3>';
    } else if (/^-\s+/.test(trimmed)) {
      flushPara();
      if (inOl) {
        out += '</ol>';
        inOl = false;
      }
      if (!inUl) {
        out += '<ul>';
        inUl = true;
      }
      out += '<li>' + formatInline(trimmed.replace(/^-\s+/, '')) + '</li>';
    } else if (/^\d+\.\s+/.test(trimmed)) {
      flushPara();
      if (inUl) {
        out += '</ul>';
        inUl = false;
      }
      if (!inOl) {
        out += '<ol>';
        inOl = true;
      }
      out += '<li>' + formatInline(trimmed.replace(/^\d+\.\s+/, '')) + '</li>';
    } else if (trimmed === '') {
      flushPara();
      closeLists();
    } else {
      closeLists();
      para.push(trimmed);
    }
  }
  flushPara();
  closeLists();
  flushTable();
  return out || '<p>No content.</p>';
}
