// Let the browser wrap labels and size the branches before drawing their connectors.
// Both views share the same labels, buttons, and expanded branches.
function roadmapGraph(container, onSkill, closeSkill) {
  const tree = document.createElement('div');
  tree.className = 'rm-tree';
  const wires = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  wires.setAttribute('aria-hidden', 'true');
  container.replaceChildren(tree);
  let root;
  let classic = false;
  let simulation;
  let stretch;
  let fitScale = 1;
  let layoutWidth;
  let layoutHeight;
  let nodes = [];
  let links = [];
  const collapsed = new Set();

  function linkNodes() {
    if (!root || !tree.clientWidth) return;
    const origin = tree.getBoundingClientRect();
    const scale = origin.width / tree.offsetWidth;
    const rect = el => {
      const box = el.getBoundingClientRect();
      return {
        left: (box.left - origin.left) / scale,
        top: (box.top - origin.top) / scale,
        width: box.width / scale, height: box.height / scale
      };
    };
    const vertical = tree.classList.contains('vertical');
    const positions = links.map(({source, target}) => [rect(source.el), rect(target.el)]);
    positions.forEach(([from, to], index) => {
      const {path, primary} = links[index];
      const top = from.top + from.height;
      const x = from.left + from.width / 2;
      const end = to.left + to.width / 2;
      const mid = (top + to.top) / 2;
      if (primary && !vertical) {
        path.setAttribute('d', `M${x},${top} V${mid} H${end} V${to.top}`);
      } else {
        const rail = from.left + 9;
        const y = to.top + to.height / 2;
        path.setAttribute('d', `M${rail},${top} V${y} H${to.left}`);
      }
    });
  }

  const canvas = window.d3 && d3.select(container);
  const zoom = canvas && d3.zoom().scaleExtent([0.25, 3])
    .filter(event => {
      // Keep normal article scrolling available over the map.
      if (event.type === 'wheel') return event.ctrlKey || event.metaKey;
      if (event.touches) return event.touches.length > 1 || d3.zoomTransform(container).k > fitScale;
      return !event.button && event.type !== 'dblclick';
    })
    .on('zoom', event => {
      const {x, y, k} = event.transform;
      container.style.touchAction = classic && k > fitScale ? 'none' : 'pan-y';
      tree.style.transform = `translate(${x}px, ${y}px) scale(${k})`;
    });
  if (canvas) canvas.call(zoom);

  const drag = canvas && d3.drag().container(container).touchable(false).clickDistance(4)
    .on('drag', function(event, node) {
      const scale = d3.zoomTransform(container).k;
      if (classic) {
        node.fx = (node.fx ?? node.x) + event.dx / scale;
        node.fy = (node.fy ?? node.y) + event.dy / (scale * stretch);
        simulation.alphaTarget(0.25).restart();
        return;
      }
      this.style.left = (parseFloat(this.style.left || 0) + event.dx / scale) + 'px';
      this.style.top = (parseFloat(this.style.top || 0) + event.dy / scale) + 'px';
      linkNodes();
    })
    .on('end', (event, node) => {
      if (!classic) return;
      if (node !== nodes[0]) node.fx = node.fy = null;
      simulation.alphaTarget(0);
    });

  function drawClassic() {
    for (const node of nodes) {
      node.el.style.left = (node.x - node.w / 2) + 'px';
      node.el.style.top = (node.y * stretch - node.h / 2) + 'px';
    }
    for (const {source, target, path} of links) {
      const y1 = source.y * stretch;
      const y2 = target.y * stretch;
      const radius = Math.hypot(target.x - source.x, y2 - y1) * 1.5;
      path.setAttribute('d', `M${source.x},${y1} A${radius},${radius} 0 0,1 ${target.x},${y2}`);
    }
  }

  function layoutClassic() {
    // Seed each branch in its own sector, allowing more vertical room on narrow screens.
    stretch = Math.max(0.52, Math.min(1.6, tree.clientHeight / tree.clientWidth));
    for (const node of nodes) {
      node.w = node.el.offsetWidth;
      node.h = node.el.offsetHeight;
      node.vx = node.vy = 0;
    }
    const center = nodes[0];
    center.x = center.y = center.fx = center.fy = 0;
    function seed(parent, angle, spread, distance) {
      if (!parent.children.length) return;
      const step = spread / parent.children.length;
      parent.children.forEach((child, i) => {
        const theta = angle + (i - (parent.children.length - 1) / 2) * step;
        child.x = parent.x + Math.cos(theta) * distance;
        child.y = parent.y + Math.sin(theta) * distance;
        seed(child, theta, Math.PI, 155);
      });
    }
    seed(center, Math.PI / 2, 2 * Math.PI, 240);
    simulation = d3.forceSimulation(nodes).stop()
      .force('link', d3.forceLink(links).distance(link => link.primary ? 210 : 155).strength(0.8))
      .force('charge', d3.forceManyBody().strength(-950))
      // Retain each branch's initial direction as the repulsion spreads out its labels.
      .force('x', d3.forceX(n => n.x).strength(0.20))
      .force('y', d3.forceY(n => n.y).strength(0.20))
      .force('collision', d3.forceCollide(n => Math.hypot(n.w, n.h / stretch) / 2 + 8).iterations(3))
      .on('tick', drawClassic);
    // Settle before first paint. The force simulation only runs live while rearranging nodes.
    simulation.tick(160);
    drawClassic();
  }

  function fit() {
    if (classic) {
      const left = d3.min(nodes, n => n.x - n.w / 2);
      const right = d3.max(nodes, n => n.x + n.w / 2);
      const top = d3.min(nodes, n => n.y * stretch - n.h / 2);
      const bottom = d3.max(nodes, n => n.y * stretch + n.h / 2);
      const w = tree.clientWidth, h = tree.clientHeight;
      fitScale = Math.min(1.15, (w - 36) / (right - left), (h - 36) / (bottom - top));
      zoom.scaleExtent([Math.min(0.25, fitScale), 3]);
      canvas.call(zoom.transform, d3.zoomIdentity.translate(w / 2, h / 2)
        .scale(fitScale).translate(-(left + right) / 2, -(top + bottom) / 2));
      return;
    }
    fitScale = 1;
    if (canvas) {
      zoom.scaleExtent([0.25, 3]);
      canvas.call(zoom.transform, d3.zoomIdentity);
    }
    for (const node of tree.querySelectorAll('.node')) {
      node.style.removeProperty('left');
      node.style.removeProperty('top');
    }
    linkNodes();
  }

  function layout() {
    simulation?.stop();
    if (!root || !container.clientWidth) return;
    tree.classList.toggle('vertical', !classic && container.id !== 'example-map' && container.clientWidth / root.children.length < 158);
    if (classic) layoutClassic();
    fit();
    layoutWidth = tree.clientWidth;
    layoutHeight = tree.clientHeight;
  }

  function branch(data, depth, parent, focus) {
    const group = document.createElement('div');
    group.className = 'rm-group';
    const expandable = data.children?.length > 0;
    const interactive = expandable || onSkill;
    const el = document.createElement(interactive ? 'button' : 'div');
    el.className = 'node ' + (depth === 0 ? 'node-root' : expandable ? 'node-cat' : 'node-leaf');
    el.textContent = data.name;
    if (interactive) {
      el.type = 'button';
      if (expandable) el.setAttribute('aria-expanded', String(!collapsed.has(data)));
      el.addEventListener('click', () => {
        if (!expandable) return onSkill(data.name, el);
        if (collapsed.has(data)) collapsed.delete(data);
        else collapsed.add(data);
        render(data);
      });
    }
    const node = {el, children: []};
    nodes.push(node);
    if (drag) d3.select(el).datum(node).call(drag);
    if (data === focus) el.dataset.focus = 'true';
    group.append(el);
    if (parent) {
      const path = document.createElementNS(wires.namespaceURI, 'path');
      if (depth === 1) path.setAttribute('class', 'primary');
      wires.append(path);
      parent.children.push(node);
      links.push({source: parent, target: node, path, primary: depth === 1});
    }
    if (expandable && !collapsed.has(data)) {
      const list = document.createElement('div');
      list.className = depth ? 'rm-leaves' : 'rm-columns';
      for (const child of data.children) list.append(branch(child, depth + 1, node, focus));
      group.append(list);
    }
    return group;
  }

  function render(focus) {
    nodes = [];
    links = [];
    wires.replaceChildren();
    tree.style.setProperty('--columns', root.children.length);
    tree.replaceChildren(wires, branch(root, 0, null, focus));
    layout();
    tree.querySelector('[data-focus]')?.focus({preventScroll: true});
  }

  // Ignore size notifications already handled by a render or a view switch.
  new ResizeObserver(() => requestAnimationFrame(() => {
    if (tree.clientWidth !== layoutWidth || tree.clientHeight !== layoutHeight) layout();
  })).observe(tree);
  if (document.fonts.status === 'loading') document.fonts.ready.then(layout);

  const controls = container.parentElement.querySelector('.rm-canvas-actions');
  controls.hidden = false;
  for (const button of controls.querySelectorAll('[data-action]')) {
    const action = button.dataset.action;
    if (action.startsWith('zoom')) button.hidden = !canvas;
    button.addEventListener('click', () => {
      if (!root) return;
      if (action.startsWith('zoom')) {
        // Reach readable labels in fewer taps on small screens.
        const step = classic && fitScale < 0.5 ? 1.25 ** 2 : 1.25;
        canvas.call(zoom.scaleBy, action === 'zoom-in' ? step : 1 / step);
        return;
      }
      closeSkill?.();
      if (action === 'fit') return fit();
      collapsed.clear();
      if (action === 'collapse') root.children.forEach(child => collapsed.add(child));
      render();
    });
  }

  return {
    setClassic(value) {
      classic = value;
      tree.classList.toggle('classic', classic);
      layout();
    },
    show(data) {
      root = data;
      collapsed.clear();
      render();
    }
  };
}

// The sample and the generated map use one preference. Changing it never requests a new map.
function setupRoadmapViews(graph, closeSkill) {
  const sample = document.getElementById('example-map');
  let preview;
  if (sample) {
    // Use the same interactive renderer for both views of the example.
    const data = {
      name: sample.querySelector('strong').textContent,
      children: Array.from(sample.querySelectorAll('dl > div'), branch => ({
        name: branch.querySelector('dt').textContent,
        children: Array.from(branch.querySelectorAll('dd'), skill => ({name: skill.textContent}))
      }))
    };
    preview = roadmapGraph(sample);
    preview.show(data);
  }
  if (!window.d3) return;
  const key = 'resumate-roadmap-view';
  const groups = document.querySelectorAll('.rm-views');
  let view = 'structured';
  try {
    if (localStorage.getItem(key) === 'classic') view = 'classic';
  } catch { /* Storage is optional. */ }

  function update() {
    const classic = view === 'classic';
    for (const group of groups) {
      for (const button of group.querySelectorAll('button')) {
        button.setAttribute('aria-pressed', String(button.dataset.view === view));
      }
    }
    graph?.setClassic(classic);
    preview?.setClassic(classic);
  }
  for (const group of groups) {
    group.hidden = false;
    group.addEventListener('click', event => {
      const button = event.target.closest('button');
      if (!button || button.getAttribute('aria-pressed') === 'true') return;
      closeSkill?.();
      view = button.dataset.view;
      try { localStorage.setItem(key, view) } catch { /* Keep this page usable. */ }
      update();
    });
  }
  update();
}

const guide = document.getElementById('detail-svg');
if (guide) {
  const graph = roadmapGraph(guide);
  setupRoadmapViews(graph);
  graph.show(JSON.parse(document.getElementById('rm-track-data').textContent));
} else if (!document.getElementById('role-form')) {
  setupRoadmapViews();
}
