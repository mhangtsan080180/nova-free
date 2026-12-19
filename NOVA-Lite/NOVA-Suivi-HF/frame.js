// Isolated content script. No network requests, clicks or form access.
(() => {
  'use strict';
  const hub = 'https://huggingface.co';
  if (parent === window || parent !== top || location.ancestorOrigins[0] !== hub) return;
  const soul = location.hostname === 'soul-ailab-soulx-flashhead.hf.space';
  const output = soul ? '#component-20' : '.gradio-video:not(:has(input[type=file]))';
  const task = '[data-job-id],[data-generation-id],[data-task-id]';
  const activity = '[role=progressbar],.progress-bar,.eta-bar,[aria-busy=true]';
  const visible = el => el.getClientRects().length > 0;
  let run = null;
  let snapshot = [];
  const profile = chrome.runtime.sendMessage('profile').catch(() => null);
  const prefix = 'nova-output:' + location.hostname + ':';
  const file = /^\/gradio_api\/file=\/tmp\/gradio\/[\w-]+\/[\w.-]+\.mp4$/;
  const valid = item => item && item.until > Date.now() && item.until <= Date.now()+86400000
    && typeof item.path === 'string' && file.test(item.path) && !item.path.includes('..');
  // Only watch runs sampled while busy. Never archive arbitrary browsing history.
  async function remember(current, results) {
    const key = prefix + current.receipt;
    if (current.failed || results.length > 1) {
      current.failed = true;
      await chrome.storage.local.remove(key);
      return;
    }
    if (current.saved || results.length !== 1 || current.busy) return;
    const item = {path:new URL(results[0]).pathname, until:current.until};
    if (!valid(item)) return;
    current.saved = true;
    await chrome.storage.local.set({[key]:item});
  }
  async function prune() {
    const items = await chrome.storage.local.get(null);
    const stale = Object.keys(items).filter(k=>k.startsWith(prefix) && !valid(items[k]));
    if (stale.length) await chrome.storage.local.remove(stale);
  }
  prune().catch(()=>{});

  async function durableId(key) {
    // Never use a widget number, a session hash or the output URL as a job ID.
    if (!/^[a-zA-Z0-9_-]{16,128}$/.test(key) || !/\d/.test(key)) return null;
    const salt = await profile;
    if (!salt) return null;
    const data = new TextEncoder().encode([salt, location.origin, key].join(':'));
    const bytes = new Uint8Array(await crypto.subtle.digest('SHA-256', data));
    return Array.from(bytes, b => b.toString(16).padStart(2,'0')).join('');
  }

  function collect(card) {
    const links = new Set();
    for (const el of card.querySelectorAll('a[href],video,source')) {
      const raw = el.href || el.currentSrc || el.src;
      if (!raw || raw.length > 4096) continue;
      let u;
      try { u = new URL(raw, location.href); } catch { continue; }
      if (u.origin !== location.origin || u.username || u.password || u.search || u.hash) continue;
      if (/^\/gradio_api\/file=\/tmp\/gradio\/[\w-]+\/[\w.-]+\.mp4$/.test(u.pathname) ||
          (soul && /^\/gradio_api\/stream\/[\w-]{6,40}\/\d{1,30}\/20\/playlist-file$/.test(u.pathname))) {
        links.add(u.href);
      }
    }
    return [...links];
  }

  function observe() {
    const outputs = [...document.querySelectorAll(output)];
    const cards = outputs.length ? outputs : [...document.querySelectorAll(task)];
    if (cards.length !== 1) {
      run = null;
      snapshot = cards.length ? 'ambiguous' : [];
      return;
    }
    const card = cards[0];
    const job = card.closest(task) || card;
    const key = job.dataset.jobId || job.dataset.generationId || job.dataset.taskId || '';
    const status = (job.dataset.status || job.dataset.state || '').toLowerCase();
    const busy = /^(queued|pending|running|processing|generating|in_progress|loading)$/.test(status)
      || job.matches('[aria-busy=true]') || [...job.querySelectorAll(activity)].some(visible);
    const failed = /^(error|failed|cancelled|canceled)$/.test(status)
      || [...job.querySelectorAll('.error,[data-status=error]')].some(visible);
    const links = collect(card);
    // Gradio may reuse one output widget for successive jobs. Never identify a
    // render by the widget alone. Lose the token on reload, replacement or new run.
    if (!run || run.card !== card || run.key !== key || (busy && !run.busy)) {
      run = {card, key, busy, id: 'hf:' + crypto.randomUUID(), prior: new Set(links),
             durable:durableId(key).catch(() => null), observedBusy:busy};
    }
    run.busy = busy;
    if (failed) run.failed = true;
    const fresh = links.filter(link => !run.prior.has(link));
    if (!busy && fresh.length) {
      if (run.result && !fresh.includes(run.result)) run.failed = true;
      run.result = fresh[0];
    }
    // A restored page can already contain the finished output. Offer it only
    // for a completed job with a matching durable identity checked by NOVA.
    const complete = /^(completed|complete|success|succeeded|done|finished)$/.test(status);
    const results = run.observedBusy ? fresh : complete && key ? links : [];
    if (run.receipt) remember(run, results).catch(()=>{});
    snapshot = [{id:run.id, busy, failed:!!run.failed || results.length > 1,
                 links:busy ? [] : results.slice(0,1), previous:busy ? [...run.prior].slice(0,8) : []}];
  }

  function sample() {
    try { observe(); } catch { run = null; snapshot = 'unreadable'; }
  }
  const observer = new MutationObserver(sample);
  observer.observe(document.documentElement, {subtree:true, childList:true, attributes:true,
    attributeFilter:['data-job-id','data-generation-id','data-task-id','data-state','data-status',
                     'aria-busy','src','href','class','hidden','style']});
  sample();
  addEventListener('message', async event => {
    if (event.source !== parent || event.origin !== hub || typeof event.data !== 'string'
        || !/^nova-hf-v1:[0-9a-f-]{36}(?::[a-f0-9]{32})?$/.test(event.data)) return;
    sample();
    const current = run;
    const lookup = event.data.split(':')[2];
    if (lookup) {
      const key = prefix + lookup;
      const item = (await chrome.storage.local.get(key).catch(()=>({})))[key];
      if (valid(item)) {
        parent.postMessage({nova:event.data, rows:[{id:'hf:'+crypto.randomUUID(),
          receipt:lookup, cached:true, busy:false, failed:false, links:[location.origin+item.path]}]}, hub);
        return;
      }
    }
    if (current && current.busy && !current.failed && !lookup && !current.receipt) {
      current.receipt = crypto.randomUUID().replaceAll('-','');
      current.until = Date.now()+86400000;
    }
    const durable = current && await current.durable;
    if (current !== run) return;
    const rows = current && Array.isArray(snapshot) ? snapshot.map(r=>({...r,
      ...(durable ? {durable} : {}), ...(current.receipt ? {receipt:current.receipt} : {})})) : snapshot;
    parent.postMessage({nova:event.data, rows}, hub);
  });
})();
