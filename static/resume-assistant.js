// Use the same document blocks as the preview. Opening chat never submits
// personal information or makes an AI request.
function setupResumeAssistant({paper, editor, blocks, text, make, applySource}) {
  const $ = id => document.getElementById(id);
  const chat = $('rfAssistant'), launcher = $('rfAssistantLauncher');
  const input = $('rfAssistantInput'), send = $('rfAssistantSend');
  const messages = $('rfAssistantMessages'), scroll = $('rfChatScroll');
  const desktop = matchMedia('(min-width: 1120px)');
  const menus = chat.querySelectorAll('.rf-chat-menu');
  const commands = chat.querySelectorAll('[data-assistant-command]');
  let busy = false;

  function closeMenus() {
    for (const menu of menus) menu.open = false;
  }
  function toggle(open, focus = true) {
    closeMenus();
    if (open) {
      if (desktop.matches) chat.open = true;
      else chat.showModal();
    } else if (chat.open) chat.close();
    launcher.hidden = open;
    launcher.setAttribute('aria-expanded', String(open));
    if (open) resizeInput();
    if (focus) (open ? input : launcher).focus({preventScroll:true});
  }
  launcher.onclick = () => toggle(true);
  $('rfAssistantClose').onclick = () => toggle(false);
  desktop.addEventListener('change', () => toggle(false, chat.contains(document.activeElement)));
  document.addEventListener('click', event => {
    for (const menu of menus) if (!menu.contains(event.target)) menu.open = false;
  });
  chat.addEventListener('cancel', event => {
    event.preventDefault();
    toggle(false);
  });
  chat.addEventListener('keydown', event => {
    if (event.key !== 'Escape') return;
    event.stopPropagation();
    event.preventDefault();
    const menu = chat.querySelector('.rf-chat-menu[open]');
    if (menu) {
      closeMenus();
      menu.querySelector('summary').focus();
    } else toggle(false);
  });

  const clipped = (s, max) => s.length > max ? s.slice(0, max).replace(/\s+\S*$/, '') + '…' : s;
  function overview(target) {
    const name = paper.querySelector('h2')?.textContent.trim();
    const sections = Array.from(paper.querySelectorAll('section'));
    const intro = sections.find(section => /summary|profile|objective|about me/i.test(text(section.firstElementChild)));
    const summary = intro?.querySelector('p, li') || paper.querySelector(':scope > p, .rf-paper-raw > p');
    const lead = make('p', '');
    if (name) lead.append(make('strong', clipped(name, 75)), summary ? ' — ' : '');
    if (summary) lead.append(clipped(text(summary), 220));
    if (!lead.textContent) lead.append('Ask for a change to the current draft or choose a suggestion below.');
    target.replaceChildren(lead);

    for (const section of sections.filter(s => s !== intro).slice(0, 5)) {
      const heading = text(section.firstElementChild);
      const list = make('ul', '');
      const entries = blocks(section).filter(row => !row.matches('h3'));
      const labeled = entries.filter(row => row.matches('.rf-paper-row, .rf-paper-skill'));
      for (const entry of (labeled.length ? labeled : entries).slice(0, 5)) {
        const item = make('li', '');
        if (entry.matches('.rf-paper-skill')) {
          item.append(make('strong', text(entry.firstElementChild)), ' ' + clipped(text(entry.lastElementChild), 145));
        } else if (entry.matches('.rf-paper-row')) {
          const detail = entry.nextElementSibling;
          const subheading = detail?.matches('p') && detail.querySelector('em');
          const [role, dates] = subheading ? text(detail).split(' · ') : [];
          if (role) {
            item.append(make('strong', role), ' at ' + text(entry.firstElementChild));
            if (dates) item.append(' (' + dates + ')');
          } else item.append(make('strong', text(entry)));
          const highlight = (subheading ? detail : entry).nextElementSibling?.querySelector('li');
          if (highlight) item.append(' — ' + clipped(text(highlight), 145));
        } else {
          item.append(clipped(text(entry), 160));
        }
        list.append(item);
      }
      if (list.childElementCount) {
        const label = make('p', '');
        label.append(make('strong', heading));
        target.append(label, list);
      }
    }
  }
  function updateOverview() {
    const name = paper.querySelector('h2')?.textContent.trim();
    $('assistantTitle').textContent = name ? clipped(name, 75) + ' Resume' : 'Resume';
    if (!$('rfOverview').hidden) overview($('rfSummary'));
  }

  function resizeInput() {
    send.disabled = busy || !input.value.trim();
    if (!chat.open) return;
    input.style.height = 'auto';
    input.style.height = input.scrollHeight + 'px';
  }
  function setBusy(value) {
    busy = value;
    $('rfChatNew').disabled = value;
    for (const button of commands) button.disabled = value;
    resizeInput();
  }
  async function requestChange(command) {
    command = command.trim();
    if (!command || busy) return;
    closeMenus();
    const source = editor.value;
    const question = make('div', command, 'rf-prompt');
    const reply = make('div', 'Updating your draft…', 'rf-reply');
    messages.append(question, reply);
    setBusy(true);
    scroll.scrollTop = scroll.scrollHeight;
    try {
      if (/^(?:please\s+)?summari[sz]e(?:\s+(?:the|this|my|current|resume|document|draft|cv))*[.!?]*$/i.test(command)) {
        overview(reply);
        scroll.scrollTop = question.offsetTop - scroll.offsetTop;
        return;
      }
      const response = await fetch(reportPath + '/assistant', {
        method:'POST', headers:{'Content-Type':'application/json'},
        body:JSON.stringify({command, latex_code:source})
      });
      if (!response.headers.get('content-type')?.includes('application/json')) {
        throw new Error('Could not reach the assistant. Please try again.');
      }
      const result = await response.json();
      if (!response.ok || result.status !== 'success' || !result.latex_code) {
        throw new Error(result.detail || 'Could not apply that change.');
      }
      if (editor.value !== source) {
        reply.textContent = 'Your draft changed while I was working. I kept your edits. Send the request again to use the latest version.';
      } else if (result.latex_code === source) {
        reply.textContent = 'The draft is unchanged. Try a more specific instruction.';
      } else {
        applySource(result.latex_code);
        reply.textContent = result.summary;
      }
    } catch (error) {
      reply.textContent = error.message;
    } finally {
      setBusy(false);
    }
  }
  input.oninput = resizeInput;
  input.onkeydown = event => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      $('rfAssistantForm').requestSubmit();
    }
  };
  $('rfAssistantForm').onsubmit = event => {
    event.preventDefault();
    if (!busy && input.value.trim()) {
      const command = input.value;
      input.value = '';
      requestChange(command);
      input.focus();
    }
  };
  for (const button of commands) button.onclick = () => requestChange(button.dataset.assistantCommand);
  $('rfChatNew').onclick = () => {
    messages.replaceChildren();
    $('rfOverview').hidden = true;
    scroll.scrollTop = 0;
    input.value = '';
    resizeInput();
    input.focus();
  };
  $('rfChatCopy').onclick = async () => {
    closeMenus();
    try {
      const parts = [$('rfOverview'), messages].filter(node => !node.hidden && node.innerText.trim());
      if (!parts.length) return showToast('No messages to copy yet.');
      await navigator.clipboard.writeText(parts.map(node => node.innerText.trim()).join('\n\n'));
      showToast('Conversation copied');
    } catch (_) { showToast('Clipboard unavailable. Select the text to copy it.'); }
  };
  $('rfContextToggle').onclick = $('rfContextHide').onclick = () => {
    const label = $('rfChatContext');
    label.hidden = !label.hidden;
    $('rfContextToggle').textContent = label.hidden ? 'Show document label' : 'Hide document label';
    closeMenus();
    input.focus();
  };
  toggle(desktop.matches, false);
  return updateOverview;
}
