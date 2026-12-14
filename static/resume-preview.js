// Readable fallback while the PDF compiles or when the worker is unavailable.
// Only literal formatting tags are emitted. No LaTeX is executed in the page.
function renderResumePreview(paper, source, changes, originalText) {
  function format(text) {
    return text
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/\\(?:fontsize|setlength)\s*\{[^}]*\}\s*\{[^}]*\}/g, '')
      .replace(/\\(?:color|hspace|vspace|begin|end|rule|label)\*?\{[^}]*\}(\[[^\]]*\])?/g, ' ')
      .replace(/\\href\{[^}]*\}/g, '')
      .replace(/\\textbullet\b|\$\|\$/g, ' • ')
      .replace(/\\textemdash(\{\})?|---/g, ' — ')
      .replace(/--/g, '–')
      .replace(/\\([%$#_&])/g, '$1')
      .replace(/\\{0,2}\btextbf\s*\{([^{}]+)\}/g, '<strong>$1</strong>')
      .replace(/\\{0,2}\btextit\s*\{([^{}]+)\}/g, '<em>$1</em>')
      .replace(/\\\\(?:\[[^\]]*\])?/g, ' ')
      .replace(/\\[a-zA-Z]+\*?/g, '')
      .replace(/[{}\\~]/g, ' ')
      .replace(/\s+/g, ' ')
      .replace(/ +([,.:!])/g, '$1')
      .trim();
  }

  function renderSection(body) {
    // Keep wrapped lines in the same item. Start a new block at the next
    // structural command, including headings written on multiple lines.
    const blocks = body
      .replace(/\\begin\{tabular\}[^\n]*/g, '')
      .replace(/\\(?:begin|end)\{(?:itemize|enumerate|tabular)\}(?:\[[^\]]*\])?/g, '\n\n')
      .replace(/\\(?:resume(?:Sub|Item)[a-zA-Z]*List(?:Start|End)|par)\b/g, '\n\n')
      .replace(/\\\\(?:\[[^\]]*\])?(?=\s|$)/g, '\n\n')
      .replace(/\\(?:resumeSubheading|resumeProjectHeading|projectHeading|noindent|skillRow|item|resumeItem)\b/g, '\n\n$&')
      .split(/\n\s*\n/);
    let html = '';
    let listing = false;
    for (const block of blocks) {
      const line = block.trim();
      if (!line || !format(line)) continue;
      const skill = line.match(/^(?:\\skillRow|\\item\s*\{?\s*\\textbf|\\textbf)\s*\{([^{}]+)\}\s*:?\s*(?:&|\{)\s*:?\s*([\s\S]+)/);
      const isBullet = !skill && /^\\(?:item|resumeItem)\b/.test(line);
      if (isBullet !== listing) {
        html += isBullet ? '<ul>' : '</ul>';
        listing = isBullet;
      }
      if (isBullet) {
        html += '<li>' + format(line) + '</li>';
      } else if (skill) {
        html += '<div class="rf-paper-skill"><strong>' + format(skill[1]).replace(/:$/, '') +
          ':</strong><span>' + format(skill[2]) + '</span></div>';
      } else if (/^\\(?:resumeSubheading|resumeProjectHeading|projectHeading)\b/.test(line)) {
        const args = Array.from(line.matchAll(/\{((?:[^{}]|\{[^{}]*\})*)\}/g), m => format(m[1]));
        if (!args.length) {
          html += '<p>' + format(line) + '</p>';
          continue;
        }
        const project = line.startsWith('\\projectHeading');
        html += '<div class="rf-paper-row"><strong>' + args[0] + '</strong>' +
          (!project && args[1] ? '<span>' + args[1] + '</span>' : '') + '</div>';
        if (project || args.length > 2) html += '<p><em>' + args.slice(project ? 1 : 2).join(' · ') + '</em></p>';
      } else if (line.includes('\\hfill')) {
        html += '<div class="rf-paper-row"><span>' + line.split('\\hfill').map(format).join('</span><span>') + '</span></div>';
      } else {
        html += '<p>' + format(line) + '</p>';
      }
    }
    return html + (listing ? '</ul>' : '');
  }

  const documentBody = source.split('\\begin{document}').pop().split('\\end{document}')[0]
    .replace(/(^|[^\\])%[^\n]*/gm, '$1');
  const [header, ...sections] = documentBody.split(/\\section\*?\s*\{([^{}]+)\}/i);
  if (!sections.length) {
    paper.replaceChildren();
    const raw = document.createElement('div');
    raw.className = 'rf-paper-raw';
    if (originalText) raw.textContent = originalText;
    else raw.innerHTML = format(documentBody) || 'Your preview will appear here.';
    paper.append(raw);
    return;
  }

  const centered = header.match(/\\(?:begin\{center\}|centering)\s*([\s\S]*?)(?:\\end\{center\}|\\endgroup|$)/i);
  const lines = (centered ? centered[1] : header).trim().split(/\\\\(?:\[[^\]]*\])?|\\par\b/);
  const name = format(lines.shift());
  let html = name ? '<h2>' + name + '</h2>' : '';
  if (lines.length) html += '<div class="rf-paper-contact">' + format(lines.join(' ')) + '</div>';
  for (let i = 0; i < sections.length; i += 2) {
    html += '<section><h3>' + format(sections[i]) + '</h3>' + renderSection(sections[i + 1]) + '</section>';
  }
  paper.innerHTML = html;

  // Suggestions are listed in Changes Made. Only mark actual matching content.
  const normalize = text => text.toLowerCase().replace(/\s+/g, ' ').trim();
  const items = Array.from(paper.querySelectorAll('li, p, .rf-paper-skill, .rf-paper-row'));
  for (const change of changes) {
    const updated = normalize(String(change.tailored || ''));
    if (!updated || updated === normalize(String(change.original || '')) || updated.startsWith('recommended additions')) continue;
    const item = items.find(node => {
      const text = normalize(node.textContent);
      return text === updated || (updated.length >= 8 && text.includes(updated)) ||
        (node.tagName === 'LI' && updated.length >= 55 && text.startsWith(updated.slice(0, 55)));
    });
    if (item) item.classList.add('rf-change-highlight');
  }
}
