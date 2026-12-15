(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const data = JSON.parse($('resumeData').textContent);
  const paper = $('htmlPreviewFallback');
  const original = $('originalPaper');
  const frame = $('compiledResumePdf');
  const status = $('splitCompileStatus');
  const selectors = 'h2, .rf-paper-contact, h3, .rf-paper-row, .rf-paper-skill, li, p';
  const blocks = root => Array.from(root.querySelectorAll(selectors));
  const text = node => node.matches('.rf-paper-row,.rf-paper-skill')
    ? Array.from(node.children, part => part.textContent.trim()).join(' ') : node.textContent.trim();
  const lines = root => blocks(root).map(text).join('\n');
  const key = s => s.trim().toLowerCase().replace(/\s+/g, ' ');
  const make = (tag, value, cls) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    node.textContent = value;
    return node;
  };
  function button(label, action, primary = false) {
    const btn = make('button', label, 'rf-btn' + (primary ? ' rf-btn-primary' : ''));
    btn.type = 'button';
    btn.addEventListener('click', action);
    return btn;
  }
  const escaped = value => value.replace(/[\\%&#_{}$~^]/g, c =>
    ({'\\':'\\textbackslash{}','~':'\\textasciitilde{}','^':'\\textasciicircum{}'}[c] || '\\' + c));

  // Locate visible text in the document body, excluding comments, macro names,
  // layout arguments and link destinations. Never guess between duplicate hits.
  function indexSource(source) {
    const start = source.indexOf('\\begin{document}');
    let normalized = '';
    const offsets = [];
    const pattern = /\\(?:href|color|hspace|vspace|begin|end)\{[^{}]*\}|\\fontsize\{[^{}]*\}\{[^{}]*\}|\\[a-zA-Z]+\*?|\\[%$&#_{}]|%[^\n]*|[^\s{}~]/g;
    pattern.lastIndex = Math.max(0,start);
    for (let m; (m = pattern.exec(source));) {
      const token = m[0];
      if (token.startsWith('%') || /^\\[a-zA-Z]/.test(token)) continue;
      normalized += token.slice(-1).toLowerCase();
      offsets.push([m.index, pattern.lastIndex]);
    }
    return value => {
      const search = value.toLowerCase().replace(/\s/g, '').replace(/–/g,'--');
      const i = normalized.indexOf(search);
      if (!search || i < 0 || normalized.indexOf(search,i+1) >= 0) return null;
      const spans = offsets.slice(i,i+search.length);
      const from = spans[0][0], to = spans[spans.length-1][1];
      const fragment = source.slice(from,to);
      if (/\\(?:section|item|resumeItem|begin|end|href|par|hfill|skillRow)\b|(?<!\\)%/.test(fragment)) return null;
      return replacement => {
        let end = to;
        const braces = fragment.replace(/\\[{}]/g,'').match(/[{}]/g) || [];
        let depth = 0;
        for (const c of braces) {
          depth += c === '{' ? 1 : -1;
          if (depth < 0) return null;
        }
        while (depth > 0 && source[end] === '}') { depth--; end++; }
        if (depth) return null;
        return source.slice(0,from) + escaped(replacement.trim()) + source.slice(end);
      };
    };
  }

  const snapshot = () => ({source:editor.value,decisions:{...data.decisions}});
  let saved = snapshot();
  let last = snapshot();
  let lastTyping = 0;
  const undo = [];
  let saveTimer, saveInFlight, assessment, analysisTimer, analysisRun = 0;
  let pdf, building;
  const equal = (a,b) => a.source === b.source && JSON.stringify(a.decisions) === JSON.stringify(b.decisions);
  const dirty = () => !equal(snapshot(),saved);

  async function post(action, body) {
    const res = await fetch(reportPath + '/editor/' + action, {
      method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)
    });
    if (!res.ok) throw new Error((await res.json()).detail || 'Unable to process your draft.');
    return res;
  }

  async function save() {
    clearTimeout(saveTimer);
    if (saveInFlight && !await saveInFlight) return false;
    if (!dirty()) return true;
    const current = snapshot();
    $('saveStatus').textContent = 'Saving…';
    saveInFlight = (async () => {
      try {
        if (!current.source.trim()) throw new Error('Empty drafts cannot be saved.');
        let result = {revision:data.revision+1};
        if (!demo) {
          const body = new FormData();
          body.append('latex_code',current.source);
          body.append('decisions',JSON.stringify(current.decisions));
          body.append('revision',data.revision);
          const response = await fetch(reportPath+'/save-latex',{method:'POST',body});
          result = await response.json();
          if (!response.ok || result.status !== 'success') throw new Error(result.detail || 'Save failed.');
        }
        data.versions.unshift({...saved, revision:data.revision,date:new Date().toISOString()});
        data.versions.splice(12);
        data.revision = result.revision;
        saved = current;
        $('saveStatus').textContent = dirty() ? 'Unsaved' : demo ? 'Sample · session only' : 'Saved';
        if (workspace.dataset.view === 'history') renderHistory();
        return true;
      } catch (error) {
        $('saveStatus').textContent = 'Save failed';
        showToast(error.message);
        return false;
      }
    })();
    try { return await saveInFlight; } finally { saveInFlight = null; }
  }
  window.addEventListener('beforeunload', event => {
    if (!demo && dirty()) { event.preventDefault(); event.returnValue = ''; }
  });
  document.querySelector('.rf-jd-form')?.addEventListener('submit', async event => {
    event.preventDefault();
    const form = event.currentTarget;
    if (await save()) form.submit();
  });
  function commit(next, typing = false, remember = true) {
    if (equal(next,last)) return;
    const now = Date.now();
    if (remember && (!typing || now-lastTyping > 850)) {
      undo.push(last);
      if (undo.length>30) undo.shift();
    }
    lastTyping = typing ? now : 0;
    if (editor.value !== next.source) editor.value = next.source;
    data.decisions = {...next.decisions};
    last = snapshot();
    $('undoDraft').disabled = !undo.length;
    $('saveStatus').textContent = dirty() ? 'Unsaved' : demo ? 'Sample · session only' : 'Saved';
    clearTimeout(saveTimer);
    saveTimer = setTimeout(save, typing ? 900 : 100);
    discardPdf();
    refresh();
  }
  $('undoDraft').onclick = () => { if (undo.length) commit(undo.pop(),false,false); };
  editor.addEventListener('input', () => commit(snapshot(), true));
  $('saveLatexBtn').onclick = save;

  function renderHistory() {
    const list = $('versions');
    list.replaceChildren();
    const add = (label, item) => {
      const row = make('div','','rf-history-row');
      const restore = button('Restore',()=> {
        commit(item);
        view('compare');
        showToast('Version restored. Use Undo to go back.');
      });
      restore.disabled = equal(item,snapshot());
      row.append(make('span',label),restore);
      list.append(row);
    };
    add('Original resume',{source:data.original,decisions:{}});
    for (const item of data.versions) {
      const when = item.date ? new Date(item.date).toLocaleString() : 'Initial draft';
      add('Version '+item.revision+' · '+when,item);
    }
  }

  function markDifferences(root,other) {
    const counts = new Map();
    for (const line of blocks(other)) counts.set(key(text(line)),(counts.get(key(text(line)))||0)+1);
    for (const line of blocks(root)) {
      const k = key(text(line));
      const remaining = counts.get(k)||0;
      line.classList.toggle('rf-change-highlight',remaining===0);
      counts.set(k,remaining-1);
    }
  }

  const proposalEdits = new Map();
  function renderReview() {
    const list = $('reviewCards');
    list.replaceChildren();
    const find = indexSource(editor.value);
    const pending = data.changes.filter((_,i)=>!data.decisions[i]).length;
    $('pendingCount').textContent = pending;
    $('reviewTitle').textContent = pending ? pending+' suggestion'+(pending===1?'':'s')+' to review' : 'Review complete';
    if (!data.changes.length) list.append(make('p','No suggested rewrites. You can still edit your text or check job keywords.'));
    data.changes.forEach((change,i)=>{
      const card = make('div','','rf-review-card');
      const state = data.decisions[i];
      const recommendation = /^recommended additions:/i.test(change.tailored);
      const target = recommendation ? change.tailored.split(':').slice(1).join(':').trim() : change.tailored;
      const already = key(lines(paper)).includes(key(target));
      const apply = find(change.original);
      card.append(make('strong',change.section));
      if (!recommendation) card.append(make('p',change.original,'rf-muted'));
      card.append(make('p',change.tailored,'rf-proposal'),make('p',change.reason,'rf-muted'));
      const tools = make('div','','rf-tools rf-wrap-tools');
      function decide(value,source=editor.value) {
        const decisions = {...data.decisions};
        if (value) decisions[i] = value; else delete decisions[i];
        commit({source,decisions});
      }
      if (state) {
        tools.append(make('strong',state==='accepted'?'Accepted':'Skipped'));
        if (state==='skipped') tools.append(button('Reconsider',()=>decide(null)));
      } else {
        const input = document.createElement('textarea');
        input.value = proposalEdits.get(i) ?? target;
        input.oninput = () => proposalEdits.set(i,input.value);
        input.rows = recommendation ? 2 : 3;
        input.setAttribute('aria-label','Proposed change '+(i+1));
        input.className = 'rf-jd-textarea';
        if (!already) {
          card.querySelector('.rf-proposal').replaceWith(input);
          if (recommendation) card.insertBefore(make('p','Remove skills you cannot verify. Confirming adds this list to your resume.'),input);
        }
        const accept = () => {
          const value = input.value.trim();
          if (!value) return showToast('Enter the wording you want to use.');
          let source = editor.value;
          if (!already && recommendation) {
            const matches = [...source.matchAll(/\\section\*?\{[^{}]*skills[^{}]*\}/ig)];
            const insert = matches.length ? matches[0].index+matches[0][0].length : source.lastIndexOf('\\end{document}');
            if (insert<0) return showToast('Add the missing end of document first.');
            const heading = matches.length ? '' : '\\section*{Skills}\n';
            source = source.slice(0,insert)+'\n'+heading+escaped(value)+'\\par\n'+source.slice(insert);
          } else if (!already) {
            source = apply?.(value);
            if (!source) return openManual(change,value);
          }
          decide('accepted',source);
          paper.querySelector('.rf-change-highlight')?.scrollIntoView({block:'nearest'});
        };
        tools.append(button(already?'Keep current wording':recommendation?'Confirm skills & add':'Accept',accept,true));
        tools.append(button(already?'Revert':'Skip',()=>{
          if (!already) return decide('skipped');
          const next = !recommendation && find(target)?.(change.original);
          if (!next) return openManual(change,change.original);
          decide('skipped',next);
        }));
      }
      card.append(tools);
      list.append(card);
    });
  }
  function openManual(change,value) {
    view('visual');
    const hint = make('div','','rf-review-card');
    hint.append(make('strong','Choose the line to replace'),make('p','The original wording is missing, repeated or specially formatted. Select a matching line below to review the replacement.'));
    $('textFields').prepend(hint);
    $('textFields').querySelectorAll('button').forEach(btn=>{
      btn.onclick=()=>editLine(btn.targetLine,value,data.changes.indexOf(change));
    });
  }

  let editable = new Map();
  function visualFields() {
    const fields = $('textFields');
    fields.replaceChildren();
    editable = new Map();
    const find = indexSource(editor.value);
    for (const line of blocks(paper)) {
      const parts = line.matches('.rf-paper-row,.rf-paper-skill') ? line.children : [line];
      for (const part of parts) {
        const value = text(part);
        const apply = find(value);
        if (!apply || !apply(value)) {
          if (line.matches('h3')) fields.append(make('h3',value));
          continue;
        }
        const btn = button(value,()=>editLine(part));
        btn.className = 'rf-edit-line';
        btn.targetLine = part;
        editable.set(part,{apply,btn});
        part.classList.add('rf-editable');
        if (line.matches('h3')) btn.classList.add('rf-edit-heading');
        fields.append(btn);
      }
    }
    if (!editable.size) fields.append(make('p','This template needs the LaTeX editor. Open Code + Preview.'));
  }

  function editLine(part,suggestion,index) {
    const entry = editable.get(part);
    if (!entry) return;
    const box = make('div','','rf-review-card');
    const input = document.createElement('textarea');
    input.className = 'rf-jd-textarea';
    input.rows = Math.min(8,Math.max(2,Math.ceil(text(part).length/48)));
    input.value = suggestion ?? text(part);
    input.setAttribute('aria-label','Edit resume text');
    const tools = make('div','','rf-tools');
    tools.append(button('Apply edit',()=>{
      if (!input.value.trim()) return showToast('Enter the text you want to keep.');
      const source = entry.apply(input.value);
      if (!source) return showToast('Use Code + Preview to edit this formatting.');
      const next = snapshot();
      next.source = source;
      if (index!==undefined) next.decisions[index]='accepted';
      commit(next);
      if (index!==undefined) view('review');
      else visualFields();
    },true),button('Cancel',visualFields));
    if (suggestion) box.append(make('p',text(part),'rf-muted'));
    box.append(input,tools);
    entry.btn.replaceWith(box);
    box.scrollIntoView({block:'nearest'});
    input.focus();
  }
  paper.addEventListener('click',e=>{
    if (workspace.dataset.view==='visual') editLine(e.target.closest('.rf-editable'));
  });

  function refresh() {
    renderResumePreview(paper,editor.value);
    markDifferences(original,paper);
    markDifferences(paper,original);
    const mode=workspace.dataset.view;
    if (mode==='review') renderReview();
    if (mode==='visual') visualFields();
    if (mode==='history') renderHistory();
    $('pendingCount').textContent = data.changes.filter((c,i)=>!data.decisions[i]).length;
    assessment = null;
    const run=++analysisRun;
    $('scoreEstimate').textContent = 'Checking…';
    $('checkSummary').textContent = 'Checking your draft…';
    $('confirmDownload').disabled = true;
    clearTimeout(analysisTimer);
    analysisTimer=setTimeout(()=>check(run),250);
  }

  async function check(run) {
    const before = lines(original), after = lines(paper);
    try {
      const result = await (await post('analyze',{before,after})).json();
      if(run!==analysisRun) return;
      const missing = Array.from(original.querySelectorAll('h3')).map(text)
        .filter(name=>![...paper.querySelectorAll('h3')].some(node=>key(text(node))===key(name)));
      if(missing.length) result.issues.unshift('Missing or renamed sections — '+missing.join(', '));
      if(!editor.value.includes('\\end{document}') || !editor.value.includes('\\begin{document}'))
        result.issues.unshift('Incomplete LaTeX document. Check the beginning and end.');
      if (text(original.querySelector('h2')||original).split('\n')[0]!==text(paper.querySelector('h2')||paper).split('\n')[0])
        result.issues.unshift('The name or header changed. Confirm your identity.');
      const pending = data.changes.filter((c,i)=>!data.decisions[i]).length;
      if (pending) result.issues.push(pending+' pending suggestion'+(pending===1?' is':'s are')+' excluded from this draft.');
      assessment=result;
      if (pdf) displayPdf();
      $('scoreEstimate').textContent='Estimate  '+result.before+' → '+result.after+' / 10';
      $('checksBtn').textContent='Checks · '+result.issues.length;
      $('checkSummary').textContent=result.issues.length?'Review the following before sharing.':'No issues detected by the automated checks.';
      $('checkList').replaceChildren(...result.issues.map(s=>make('li',s)));
      $('matchTitle').textContent=result.job?'Job description keywords':'Role keywords';
      const keywords=$('keywordGroups');
      keywords.replaceChildren();
      for(const [group,label] of [['matched','Matched'],['missing','Missing'],['confirm','New · verify experience']]) {
        const values=result.keywords[group];
        keywords.append(make('strong',label+' ('+values.length+')'),make('p',values.join(' · ')||'None','rf-muted'));
      }
      $('confirmDownload').disabled=!after;
      $('confirmDownload').textContent=result.issues.length?'I reviewed these · Download PDF':'Download PDF ↓';
    } catch (err) {
      if (run!==analysisRun) return;
      $('checkSummary').textContent='Could not run checks. Check your connection and retry.';
      $('scoreEstimate').textContent='Estimate unavailable';
      $('checkList').replaceChildren(button('Retry',refresh));
    }
  }

  function view(mode) {
    const tools=['review','history','visual','checks'];
    workspace.dataset.view=mode;
    workspace.querySelectorAll('.rf-nav-btn').forEach(btn=>btn.setAttribute('aria-pressed',String(btn.dataset.view===mode)));
    $('reviewPane').hidden=!tools.includes(mode);
    $('originalPane').hidden=mode!=='compare';
    workspace.querySelector('.rf-split-code').hidden=mode!=='workspace';
    $('previewTitle').textContent=mode==='compare'?'Updated draft':'Current draft';
    for (const name of tools) $(name+'Panel').hidden=name!==mode;
    $('panelName').textContent=({review:'Review changes',visual:'Visual editor',history:'Saved drafts',checks:'Final checks'})[mode]||'';
    $('panelScroll').scrollTop=0;
    $('showChecks').hidden=mode==='checks';
    $('showChecks').textContent=mode==='review'?'Edit text →':mode==='visual'?'Compare →':'Checks →';
    $('showChecks').onclick=()=>view(mode==='review'?'visual':mode==='visual'?'compare':'checks');
    if (mode==='visual') visualFields();
    if (mode==='review') renderReview();
    if (mode==='history') renderHistory();
    displayPdf();
    if (mode==='preview' && !pdf) compile();
  }
  document.querySelectorAll('.rf-nav-btn').forEach(btn=>btn.onclick=()=>view(btn.dataset.view));
  document.querySelectorAll('[data-next]').forEach(btn=>btn.onclick=()=>view(btn.dataset.next));
  $('checksBtn').onclick=()=>view('checks');
  $('historyBtn').onclick=()=>view('history');

  function rows() {
    return blocks(paper).map(line=>{
      let kind = ({H2:'name',H3:'heading',LI:'bullet'})[line.tagName] || 'line';
      if (line.matches('.rf-paper-row')) kind='role';
      if (line.matches('.rf-paper-contact')) kind='contact';
      return [kind,text(line)];
    });
  }
  function displayPdf() {
    const ready = $('readyDownload');
    ready.hidden = !pdf || !assessment;
    $('confirmDownload').hidden = !ready.hidden;
    $('pdfNotice').hidden = !pdf;
    if (pdf) {
      const standard = pdf.label === 'Standard PDF';
      $('pdfNotice').textContent = standard
        ? 'Standard PDF uses the extracted preview text and a simplified layout. Check all pages before downloading.'
        : 'LaTeX PDF compiled from your current draft.';
      ready.href = pdf.url;
      ready.download = standard ? 'resume-standard.pdf' : 'resume.pdf';
      ready.textContent = 'Download ' + pdf.label + ' ↓';
    } else ready.removeAttribute('href');
    const show = pdf && ['preview','workspace','checks'].includes(workspace.dataset.view) && !pdf.blocked;
    frame.hidden=!show;
    $('previewScroll').hidden=!!show;
    status.textContent=show?pdf.label:'Text preview';
    if (show && frame.getAttribute('src')!==pdf.url) frame.src=pdf.url;
  }
  document.addEventListener('securitypolicyviolation',event=>{
    if (event.effectiveDirective==='frame-src' && !frame.hidden && pdf) {
      pdf.blocked=true;
      displayPdf();
      showToast('Embedded viewer blocked. The PDF is still available for download.');
    }
  });
  function discardPdf() {
    if (pdf) URL.revokeObjectURL(pdf.url);
    frame.removeAttribute('src');
    pdf=null;
    displayPdf();
  }
  async function buildPdf() {
    const source=editor.value;
    if (!lines(paper)) throw new Error('Enter resume content before creating a PDF.');
    if (!await save() || source!==editor.value) return;
    let response;
    if (!demo) {
      try {
        response=await fetch(reportPath+'/compiled.pdf?revision='+data.revision,{cache:'no-store'});
      } catch (_) { /* A standard PDF is available without a TeX worker. */ }
    }
    if (source!==editor.value) return;
    if (response && [401,403,404,409].includes(response.status))
      throw new Error((await response.json()).detail || 'Reload the current draft before exporting.');
    const exact=response?.ok && response.headers.get('content-type')?.includes('application/pdf');
    if (!exact) response=await post('pdf',{rows:rows()});
    const blob=await response.blob();
    if (source!==editor.value) return;
    if (await blob.slice(0,5).text()!=='%PDF-') throw new Error('Invalid PDF response. Please retry.');
    discardPdf();
    pdf={url:URL.createObjectURL(blob),label:exact?'LaTeX PDF':'Standard PDF',source};
    if (!exact && !demo) showToast('LaTeX unavailable. Standard PDF uses the text preview layout.');
    displayPdf();
  }
  async function compile() {
    if (building) return building;
    $('compileBtn').disabled=true;
    status.textContent='Preparing PDF…';
    building=buildPdf().catch(error=>showToast(error.message)).finally(()=>{
      building=null;
      $('compileBtn').disabled=false;
      displayPdf();
    });
    return building;
  }
  let autoCompileTimer;
  function queueAutoCompile() {
    if (demo) return;
    clearTimeout(autoCompileTimer);
    status.textContent='Waiting to compile…';
    autoCompileTimer=setTimeout(()=>compile(),1200);
  }
  function addAssistantMessage(message, role) {
    const box=$('rfAssistantMessages');
    if (!box) return;
    const node=make('div',message,'rf-chat-message rf-chat-'+role);
    box.appendChild(node); box.scrollTop=box.scrollHeight;
  }
  async function applyAssistantCommand(command) {
    const input=$('rfAssistantInput'), send=$('rfAssistantSend');
    if (!command.trim()) return;
    addAssistantMessage(command.trim(),'user'); input.value=''; send.disabled=true; send.textContent='Applying…';
    try {
      const response=await fetch(reportPath+'/assistant',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({command,latex_code:editor.value})});
      const result=await response.json();
      if (!response.ok || result.status!=='success') throw new Error(result.detail||'Could not apply that change.');
      editor.value=result.latex_code;
      commit(snapshot(),false);
      addAssistantMessage(result.summary||'Applied your requested change.','assistant');
      queueAutoCompile();
    } catch(error) { addAssistantMessage(error.message,'assistant'); }
    finally { send.disabled=false; send.textContent='Apply change'; }
  }
  editor.addEventListener('input',queueAutoCompile);
  $('rfAssistantForm')?.addEventListener('submit',event=>{event.preventDefault();applyAssistantCommand($('rfAssistantInput').value);});
  document.querySelectorAll('[data-assistant-command]').forEach(btn=>btn.addEventListener('click',()=>applyAssistantCommand(btn.dataset.assistantCommand)));
  const assistant=$('rfAssistant'), assistantLauncher=$('rfAssistantLauncher');
  function toggleAssistant(open) {
    if (!assistant || !assistantLauncher) return;
    assistant.hidden=!open;
    assistantLauncher.setAttribute('aria-expanded',String(open));
    assistantLauncher.textContent=open?'✦ Close assistant':'✦ Ask resume assistant';
    if (open) $('rfAssistantInput')?.focus();
  }
  assistantLauncher?.addEventListener('click',()=>toggleAssistant(assistant.hidden));
  $('rfAssistantClose')?.addEventListener('click',()=>toggleAssistant(false));
  async function download(confirmed) {
    if (!assessment || (assessment.issues.length && !confirmed)) {
      view('checks');
      return;
    }
    const approved=assessment;
    if (!pdf) await compile();
    if (!pdf || approved!==assessment || pdf.source!==editor.value) return;
    if (pdf.label==='Standard PDF') {
      view('checks');
      return;
    }
    $('readyDownload').click();
  }
  $('compileBtn').onclick=()=>{
    if (!['workspace','preview','checks'].includes(workspace.dataset.view)) view('preview');
    else compile();
  };
  $('confirmDownload').onclick=()=>download(true);
  $('downloadPdf').onclick=()=>download(false);
  $('saveStatus').textContent=demo?'Sample · session only':'Saved';
  renderResumePreview(original,data.original);
  refresh();
  view(['#visual','#checks','#compare'].includes(location.hash) ? location.hash.slice(1) : 'review');
})();
