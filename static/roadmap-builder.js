(() => {
  const form = document.getElementById('role-form');
  const input = document.getElementById('role-query');
  const status = document.getElementById('gen-status');
  const presets = form.querySelectorAll('[data-role]');
  const example = document.getElementById('welcome');
  const viewport = document.getElementById('viewport');
  const panel = document.getElementById('skill-panel');
  const close = panel.querySelector('.rm-close');
  const graph = roadmapGraph(document.getElementById('rm-svg'), openSkill, closeSkill);
  let selectedSkill;
  let request;
  setupRoadmapViews(graph, closeSkill);

  function closeSkill() {
    request?.abort();
    panel.hidden = true;
    if (panel.contains(document.activeElement)) selectedSkill?.focus({preventScroll: true});
    selectedSkill?.classList.remove('selected');
    selectedSkill = null;
  }

  async function openSkill(name, button) {
    closeSkill();
    selectedSkill = button;
    button.classList.add('selected');
    const description = document.getElementById('panel-desc');
    const resources = document.getElementById('panel-resources');
    document.getElementById('panel-title').textContent = name;
    description.textContent = 'Loading resources…';
    resources.replaceChildren();
    panel.hidden = false;
    panel.scrollTop = 0;
    close.focus({preventScroll: true});
    request = new AbortController();
    const {signal} = request;
    let data;
    try {
      const response = await fetch('/skill-info', {
        method: 'POST', body: new URLSearchParams({skill: name}), signal
      });
      data = await response.json();
      if (!response.ok) throw new Error();
    } catch {
      if (signal.aborted) return;
      data = {
        description: 'We couldn’t load the recommended resources. Try again in a moment.',
        resources: [{label: 'Search for documentation', url: 'https://www.google.com/search?q=' + encodeURIComponent(name + ' documentation')}]
      };
    }
    if (signal.aborted) return;
    description.textContent = data.description;
    for (const item of data.resources || []) {
      let url;
      try { url = new URL(item.url) } catch { continue }
      if (!['https:', 'http:'].includes(url.protocol)) continue;
      const link = document.createElement('a');
      link.href = url.href;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      link.textContent = item.label || url.hostname;
      resources.append(link);
    }
  }

  close.onclick = closeSkill;
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && !panel.hidden) closeSkill();
  });
  document.getElementById('rm-svg').addEventListener('click', closeSkill, {capture: true});
  document.getElementById('btn-clear').onclick = () => {
    closeSkill();
    viewport.hidden = true;
    example.hidden = false;
    status.textContent = '';
    presets.forEach(btn => btn.classList.remove('active'));
    input.focus();
  };

  async function startGeneration() {
    const role = input.value.trim();
    if (!role || form.ariaBusy === 'true') return;
    closeSkill();
    form.ariaBusy = 'true';
    status.classList.remove('error');
    status.textContent = 'Building a roadmap for ' + role + '…';
    for (const control of form.elements) control.disabled = true;
    try {
      const body = new FormData();
      body.append('role', role);
      const response = await fetch('/mindmap', {method: 'POST', body});
      const data = await response.json();
      if (!response.ok || !data.children?.length) {
        throw new Error(data.error || 'No roadmap was returned. Try again.');
      }
      example.hidden = true;
      viewport.hidden = false;
      graph.show(data);
      status.textContent = 'Roadmap ready for ' + role + '.';
      presets.forEach(btn => btn.classList.toggle('active', btn.dataset.role === role));
      viewport.querySelector('.node-root').focus({preventScroll: true});
      viewport.scrollIntoView({block: 'nearest'});
    } catch (err) {
      status.classList.add('error');
      status.textContent = err instanceof SyntaxError || err instanceof TypeError
        ? 'Couldn’t load the roadmap. Check your connection and try again.' : err.message;
    } finally {
      form.ariaBusy = 'false';
      for (const control of form.elements) control.disabled = false;
      if (status.classList.contains('error')) input.focus();
    }
  }

  form.addEventListener('submit', event => {
    event.preventDefault();
    startGeneration();
  });
  presets.forEach(btn => btn.onclick = () => {
    input.value = btn.dataset.role;
    startGeneration();
  });
  const role = new URLSearchParams(location.search).get('role');
  if (role) {
    input.value = role;
    startGeneration();
  }
})();
