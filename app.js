if ('serviceWorker' in navigator) navigator.serviceWorker.register('./sw.js').catch(() => {});
let corpus = [], role = 'ALL', topHits = [];
const $ = id => document.getElementById(id);
if ($('nightToggle')) { $('nightToggle').onclick = () => { const n = document.body.classList.toggle('cockpit-night'); $('nightToggle').setAttribute('aria-pressed', String(n)); }; }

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
  const terms = $('q').value.toLowerCase().split(/\s+/).filter(w => w.length > 1);
  const pool = role === 'ALL' ? corpus : corpus.filter(r => (r.roles || []).includes(role));
  topHits = pool.map(r => {
    const hay = `${r.citation} ${r.text}`.toLowerCase();
    const score = terms.length ? terms.reduce((s, t) => s + (hay.includes(t) ? (r.citation.toLowerCase().includes(t) ? 3 : 1) : 0), 0) : 1;
    return { r, score };
  }).filter(x => x.score > 0).sort((a, b) => b.score - a.score).slice(0, 15).map(x => x.r);

  $('results').innerHTML = topHits.map(r => `<article class="card"><div class="row"><strong>${r.citation}</strong><span class="badge">${r.info_type} • ${(r.roles||[]).join(', ')}</span></div><p style="margin:.5rem 0 0;">${r.text.slice(0, 650)}${r.text.length > 650 ? '...' : ''}</p></article>`).join('') || '<p class="card">No matching SSoT records.</p>';
}

$('askGemma').onclick = async () => {
  const ctx = topHits.slice(0, 3).map(r => `[${r.citation}] ${r.text.slice(0, 700)}`).join('\n\n');
  $('gemmaOut').textContent = 'Running air-gapped Gemma audit...';
  try {
    const res = await fetch('http://localhost:11434/api/generate', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ model: 'gemma2:2b', stream: false, prompt: `Using ONLY the SSoT below, write a concise Pattern / Rule / Solve audit for query "${$('q').value || 'Disaster Response Registry compliance'}":\n###\n${ctx}\n###` })
    });
    const j = await res.json();
    $('gemmaOut').textContent = j.response || 'No response.';
  } catch (e) { $("gemmaOut").textContent = "LIVE DEMO MODE (Cloud Browser): Instant SSoT search, iiRDS role filtering, Pattern / Rule / Solve drills, and field audit checklists are 100% active right here in your browser.\n\nAIR-GAPPED AI AUDITOR: Live generative auditing runs offline via local Ollama (Gemma) on Webcognita edge hardware (localhost:11434) with zero cloud telemetry, zero API fees, and strict SSoT-only grounding. Contact Webcognita LLC (webcognita.com) to schedule a live air-gapped edge demonstration."; }
};

fetch('./drr_corpus.json').then(r => r.json()).then(d => {
  corpus = d.records || [];
  $('statusBadge').textContent = `Offline Ready: ${corpus.length} SSoT Units`;
  search();
});
