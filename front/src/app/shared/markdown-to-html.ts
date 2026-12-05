/**
 * Convert simple marketing/changelog markdown to safe HTML.
 * Supports h2/h3, paragraphs, unordered lists, **bold**, and [links](url).
 */
export function markdownToHtml(md: string): string {
  const escape = (s: string) =>
    s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

  const formatInline = (raw: string): string => {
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
  };

  const lines = md.split(/\r?\n/);
  let out = '';
  let inList = false;
  let para: string[] = [];

  const flushPara = () => {
    if (!para.length) return;
    out += '<p>' + formatInline(para.join(' ')) + '</p>';
    para = [];
  };

  const closeList = () => {
    if (!inList) return;
    out += '</ul>';
    inList = false;
  };

  for (const line of lines) {
    const trimmed = line.trimEnd();
    if (/^##\s/.test(trimmed)) {
      flushPara();
      closeList();
      out += '<h2>' + escape(trimmed.replace(/^##\s+/, '').replace(/\*\*/g, '')) + '</h2>';
    } else if (/^###\s/.test(trimmed)) {
      flushPara();
      closeList();
      out += '<h3>' + escape(trimmed.replace(/^###\s+/, '').replace(/\*\*/g, '')) + '</h3>';
    } else if (/^-\s+/.test(trimmed)) {
      flushPara();
      if (!inList) {
        out += '<ul>';
        inList = true;
      }
      out += '<li>' + formatInline(trimmed.replace(/^-\s+/, '')) + '</li>';
    } else if (trimmed === '') {
      flushPara();
      closeList();
    } else {
      closeList();
      para.push(trimmed);
    }
  }
  flushPara();
  closeList();
  return out || '<p>No content.</p>';
}
