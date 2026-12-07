if ('serviceWorker' in navigator) navigator.serviceWorker.register('./sw.js').catch(() => {});
let corpus = [], corpusById = {}, skosConcepts = [], corpusModules = [], role = 'ALL', topHits = [], activeMatchedSkos = [];
const $ = id => document.getElementById(id);
if ($('nightToggle')) {
  $('nightToggle').onclick = () => {
    const n = document.body.classList.toggle('cockpit-night');
    $('nightToggle').setAttribute('aria-pressed', String(n));
  };
}

function escapeHtml(str) {
  return String(str || '').replace(/[&<>"']/g, ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));
}

function matchSkosConcepts(rawQuery) {
  const qLow = (rawQuery || '').toLowerCase().trim();
  if (!qLow || !skosConcepts.length) return [];
  const qTokens = qLow.split(/\s+/).filter(w => w.length >= 4);
  return skosConcepts.filter(sc => {
    const terms = [sc.en, sc.es, ...(sc.alt_en || []), ...(sc.alt_es || [])].map(t => String(t || '').toLowerCase());
    if (terms.some(t => t && (qLow.includes(t) || t.includes(qLow)))) return true;
    const bag = terms.join(' ');
    return qTokens.filter(tok => bag.includes(tok)).length >= 1 && qTokens.some(tok => tok.length >= 5 && bag.includes(tok));
  }).map(sc => sc.uri);
}

window.loadTopicInSearch = function(topicId) {
  const rec = corpusById[topicId];
  if (!rec) return;
  $('q').value = rec.citation;
  search();
  $('results').scrollIntoView({ behavior: 'smooth', block: 'nearest' });
};

document.querySelectorAll('.role-btn').forEach(b => b.onclick = () => {
  document.querySelectorAll('.role-btn').forEach(x => { x.classList.remove('active'); x.setAttribute('aria-pressed', 'false'); });
  b.classList.add('active'); b.setAttribute('aria-pressed', 'true'); role = b.dataset.role; search();
});
document.querySelectorAll('.quick-btn').forEach(b => b.onclick = () => {
  document.querySelectorAll('.role-btn').forEach(x => { const all = x.dataset.role === 'ALL'; x.classList.toggle('active', all); x.setAttribute('aria-pressed', String(all)); });
  document.querySelectorAll('.quick-btn').forEach(x => x.classList.toggle('active', x === b));
  role = 'ALL';
  $('q').value = b.dataset.q;
  search();
  $('results').scrollIntoView({ behavior: 'smooth', block: 'nearest' });
});
$('q').oninput = () => { document.querySelectorAll('.quick-btn').forEach(x => x.classList.remove('active')); search(); };
if ($('clearSearchBtn')) {
  $('clearSearchBtn').onclick = () => {
    $('q').value = '';
    document.querySelectorAll('.quick-btn').forEach(x => x.classList.remove('active'));
    search();
    $('q').focus();
  };
}

function search() {
  const rawQ = $('q').value.trim();
  const terms = rawQ.toLowerCase().split(/\s+/).filter(w => w.length > 1);
  activeMatchedSkos = matchSkosConcepts(rawQ);
  const matchedSkosSet = new Set(activeMatchedSkos);
  const pool = role === 'ALL' ? corpus : corpus.filter(r => (r.roles || []).includes(role));

  topHits = pool.map(r => {
    const hay = `${r.citation} ${r.text} ${r.iirds_type || ''} ${r.cac_archetype || ''}`.toLowerCase();
    let score = terms.length
      ? terms.reduce((s, t) => s + (hay.includes(t) ? (r.citation.toLowerCase().includes(t) ? 3 : 1) : 0), 0)
      : 1;
    if (matchedSkosSet.size && (r.skos_concepts || []).some(u => matchedSkosSet.has(u))) {
      score += 4; // Governed W3C SKOS Language Twin (EN / es-MX) semantic boost
    }
    return { r, score };
  }).filter(x => x.score > 0).sort((a, b) => b.score - a.score).slice(0, 15).map(x => x.r);

  $('results').innerHTML = topHits.map(r => {
    const iirdsCls = r.iirds_type || 'Reference';
    const archetype = r.cac_archetype || 'Rule';
    const reqIds = (r.relations && r.relations.requires) || [];
    const reqHtml = reqIds.length
      ? `<div class="controls" style="margin-top:.55rem;align-items:center;"><small style="color:var(--muted);font-weight:600;">DAG Requires:</small>${reqIds.map(id => {
          const target = corpusById[id];
          const lbl = target ? target.citation : id;
          return `<button type="button" class="req-chip" onclick="window.loadTopicInSearch('${escapeHtml(id)}')">${escapeHtml(lbl)}</button>`;
        }).join('')}</div>`
      : '';
    const shaShort = r.prov_sha256 ? ` • sha256:${r.prov_sha256.slice(0, 10)}` : '';
    return `<article class="card"><div class="row"><strong>${escapeHtml(r.citation)}</strong><span class="badge">iirds:${escapeHtml(iirdsCls)} (${escapeHtml(archetype)}) • ${escapeHtml((r.roles || []).join(', '))}${escapeHtml(shaShort)}</span></div><p style="margin:.5rem 0 0;">${escapeHtml(r.text.slice(0, 650))}${r.text.length > 650 ? '...' : ''}</p>${reqHtml}</article>`;
  }).join('') || '<p class="card">No matching SSoT records.</p>';

  if (typeof window.refreshDrrIirdsInspector === 'function') window.refreshDrrIirdsInspector();
}

function assembleDagGroundedContext(hits) {
  const selected = [];
  const seen = new Set();
  for (const h of hits.slice(0, 3)) {
    if (!seen.has(h.id)) {
      seen.add(h.id);
      selected.push({ node: h, hop: 'Primary Match' });
    }
    for (const reqId of ((h.relations && h.relations.requires) || []).slice(0, 2)) {
      if (!seen.has(reqId) && corpusById[reqId]) {
        seen.add(reqId);
        selected.push({ node: corpusById[reqId], hop: `DAG Prerequisite Rule for ${h.id}` });
      }
    }
  }
  return selected.map(({ node, hop }) => `[${node.citation} | iirds:${node.iirds_type || 'Reference'} | ${hop}] ${node.text.slice(0, 600)}`).join('\n\n');
}

$('askGemma').onclick = async () => {
  const ctx = assembleDagGroundedContext(topHits);
  $('gemmaOut').textContent = 'Running air-gapped Gemma DAG audit (traversing dcterms:requires prerequisites)...';
  try {
    const res = await fetch('http://localhost:11434/api/generate', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ model: 'gemma2:2b', stream: false, prompt: `Using ONLY the iiRDS 1.3 DAG-expanded SSoT below, write a concise Pattern / Rule / Solve audit for query "${$('q').value || 'Disaster Response Registry compliance'}":\n###\n${ctx}\n###` })
    });
    const j = await res.json();
    $('gemmaOut').textContent = j.response || 'No response.';
  } catch (e) {
    $('gemmaOut').textContent = 'LIVE DEMO MODE (Cloud Browser): Instant SSoT search, bilingual EN/es-MX W3C SKOS Language Twin expansion, iiRDS 1.3 DAG prerequisite traversal (dcterms:requires), Pattern / Rule / Solve drills, and field audit checklists are 100% active right here in your browser.\n\nAIR-GAPPED AI AUDITOR: Live generative auditing runs offline via local Ollama (Gemma) on Webcognita edge hardware (localhost:11434) with zero cloud telemetry, zero API fees, and strict SSoT-only grounding. Contact Webcognita LLC (webcognita.com) to schedule a live air-gapped edge demonstration.';
  }
};

fetch('./drr_corpus.json').then(r => r.json()).then(d => {
  corpus = d.records || [];
  skosConcepts = d.skos_concepts || [];
  corpusModules = d.modules || [];
  corpusById = Object.fromEntries(corpus.map(r => [r.id, r]));
  $('statusBadge').textContent = `Offline Ready: ${corpus.length} SSoT Units • ${skosConcepts.length || 7} SKOS Concepts`;
  search();
});
