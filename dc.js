/* Minimal template runtime for the portfolio pages.
   Supports {{path}} holes in text and attributes, on*="{{fn}}" events,
   ref="{{fn}}", and <sc-for list="{{x}}" as="y">. */
(function () {
  const HOLE = /\{\{\s*([^}]+?)\s*\}\}/g;
  const ONLY = /^\{\{\s*([^}]+?)\s*\}\}$/;

  function get(scope, path) {
    const parts = path.split('.');
    let v = scope[parts[0]];
    for (let i = 1; i < parts.length && v != null; i++) v = v[parts[i]];
    return v;
  }
  function interp(str, scope) {
    return str.replace(HOLE, (_, p) => { const v = get(scope, p); return v == null ? '' : String(v); });
  }

  // Build live DOM for a template node; returns { nodes, update(scope) }.
  function build(tpl, scope) {
    if (tpl.nodeType === 3) {
      const txt = tpl.nodeValue;
      const node = document.createTextNode('');
      if (!txt.includes('{{')) { node.nodeValue = txt; return { nodes: [node], update() {} }; }
      const update = (s) => { const v = interp(txt, s); if (node.nodeValue !== v) node.nodeValue = v; };
      update(scope);
      return { nodes: [node], update };
    }
    if (tpl.nodeType !== 1) return { nodes: [], update() {} };

    if (tpl.localName === 'sc-for') return buildFor(tpl, scope);

    const el = document.importNode(tpl, false);
    const ups = [];
    for (const attr of Array.from(tpl.attributes)) {
      if (!attr.value.includes('{{')) continue;
      const name = attr.name, val = attr.value, m = ONLY.exec(val);
      el.removeAttribute(name);
      if (name.startsWith('on') && m) {
        const evt = name.slice(2).toLowerCase();
        let handler = get(scope, m[1]);
        el.addEventListener(evt, (e) => { if (typeof handler === 'function') handler(e); });
        ups.push((s) => { handler = get(s, m[1]); });
      } else if (name === 'ref' && m) {
        const fn = get(scope, m[1]);
        if (typeof fn === 'function') queueMicrotask(() => fn(el));
      } else {
        const set = (s) => {
          const v = m ? get(s, m[1]) : interp(val, s);
          if (v == null || v === false) el.removeAttribute(name);
          else { const sv = String(v); if (el.getAttribute(name) !== sv) el.setAttribute(name, sv); }
        };
        set(scope); ups.push(set);
      }
    }
    const kids = [];
    for (const c of Array.from(tpl.childNodes)) {
      const b = build(c, scope);
      b.nodes.forEach((n) => el.appendChild(n));
      kids.push(b);
    }
    return { nodes: [el], update(s) { ups.forEach((u) => u(s)); kids.forEach((k) => k.update(s)); } };
  }

  function buildFor(tpl, scope) {
    const anchor = document.createComment('for');
    const listExpr = ONLY.exec(tpl.getAttribute('list') || '');
    const as = tpl.getAttribute('as') || 'item';
    let items = [];
    const child = (s, item, i) => { const cs = Object.create(s); cs[as] = item; cs.$index = i; return cs; };
    const update = (s) => {
      const list = (listExpr ? get(s, listExpr[1]) : []) || [];
      if (list.length !== items.length) {
        items.forEach((it) => it.forEach((b) => b.nodes.forEach((n) => n.remove())));
        items = list.map((item, i) => {
          const cs = child(s, item, i);
          const bs = Array.from(tpl.childNodes).map((c) => build(c, cs));
          const parent = anchor.parentNode;
          bs.forEach((b) => b.nodes.forEach((n) => parent ? parent.insertBefore(n, anchor) : null));
          bs.forEach((b) => b.update(cs));
          return bs;
        });
      } else {
        list.forEach((item, i) => { const cs = child(s, item, i); items[i].forEach((b) => b.update(cs)); });
      }
    };
    return { nodes: [anchor], update };
  }

  class DCLogic {
    constructor(props) { this.props = props || {}; this.state = {}; }
    setState(patch) {
      const p = typeof patch === 'function' ? patch(this.state) : patch;
      this.state = Object.assign({}, this.state, p);
      this.__schedule && this.__schedule();
    }
    renderVals() { return {}; }
  }

  function mount(Component) {
    const tpl = document.getElementById('dc-tpl');
    const host = document.getElementById('dc-root');
    const comp = new Component({});
    let vals = comp.renderVals();
    const roots = Array.from(tpl.content.childNodes).map((c) => build(c, vals));
    roots.forEach((b) => b.nodes.forEach((n) => host.appendChild(n)));
    const walk = () => { vals = comp.renderVals(); roots.forEach((b) => b.update(vals)); };
    walk();
    let pending = false;
    comp.__schedule = () => { if (pending) return; pending = true; requestAnimationFrame(() => { pending = false; walk(); }); };
    queueMicrotask(() => { if (comp.componentDidMount) comp.componentDidMount(); });
    window.addEventListener('pagehide', () => { if (comp.componentWillUnmount) comp.componentWillUnmount(); });
  }

  window.DCLogic = DCLogic;
  window.DC = { mount };
})();
