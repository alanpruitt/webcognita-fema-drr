(function initDrrDrill() {
  let bank = [], idx = 0, score = 0, answered = false, activeRole = 'ALL';
  const byId = id => document.getElementById(id);
  const main = byId('main');
  if (!main) return;

  const sec = document.createElement('section');
  sec.className = 'card';
  sec.setAttribute('aria-labelledby', 'drrDrillHead');
  sec.innerHTML = `<div class="row" style="margin-bottom:0.5rem;"><h2 id="drrDrillHead" style="margin:0;font-size:1.05rem;">Readiness &amp; Credentialing Drill Mode (All Roles)</h2><span id="drrDrillScore" class="badge">Score: 0 / 0</span></div><div id="drrDrillMeta" class="controls" style="margin-bottom:0.5rem;"></div><p id="drrDrillStem" style="font-weight:600;margin:0.4rem 0 0.75rem;"></p><div id="drrDrillChoices" style="display:grid;gap:0.45rem;"></div><div class="controls" style="margin-top:0.75rem;"><button id="drrLoadSsot" type="button">Load SSoT Rule in Search</button><button id="drrNextQ" type="button">Next Scenario &rarr;</button></div><pre id="drrDrillFeedback" role="status" aria-live="polite" style="margin-top:0.65rem;">Select an answer above to view the Pattern / Rule / Solve audit.</pre>`;
  main.insertBefore(sec, byId('results'));

  function pool() {
    return activeRole === 'ALL' ? bank : bank.filter(q => q.role === activeRole);
  }
  function render(newRole) {
    if (newRole) { activeRole = newRole; idx = 0; }
    answered = false;
    const list = pool();
    byId('drrDrillHead').textContent = `Readiness & Credentialing Drill Mode (${activeRole === 'ALL' ? 'All Roles' : activeRole})`;
    if (!list.length) { byId('drrDrillStem').textContent = `No scenarios loaded for ${activeRole}.`; return; }
    const q = list[idx % list.length];
    byId('drrDrillMeta').innerHTML = `<span class="badge">Role: ${q.role}</span><span class="badge">SSoT: ${q.cite}</span><span class="badge">Scenario ${(idx % list.length) + 1} of ${list.length}</span>`;
    byId('drrDrillStem').textContent = q.stem;
    byId('drrDrillFeedback').textContent = 'Select an answer above to view the Pattern / Rule / Solve audit.';
    byId('drrDrillChoices').innerHTML = q.choices.map((c, i) => `<button type="button" class="drr-choice" data-i="${i}" aria-pressed="false" style="text-align:left;">${c}</button>`).join('');
    document.querySelectorAll('.drr-choice').forEach(btn => btn.onclick = () => {
      if (answered) return;
      answered = true;
      const ok = Number(btn.dataset.i) === q.ans;
      if (ok) score++;
      btn.setAttribute('aria-pressed', 'true');
      btn.style.borderWidth = '2px';
      btn.style.borderColor = ok ? '#4ade80' : '#f87171';
      btn.textContent = `${ok ? '[VERIFIED] ' : '[RECALIBRATE] '}${btn.textContent}`;
      byId('drrDrillScore').textContent = `Score: ${score} / ${idx + 1} (${list.length} Qs)`;
      byId('drrDrillFeedback').textContent = `${ok ? 'VERIFIED' : 'RECALIBRATE'} — ${q.cite}\n\n${q.prs}`;
    });
    byId('drrLoadSsot').onclick = () => { const inp = byId('q'); if (inp) { inp.value = q.query; inp.dispatchEvent(new Event('input')); } };
  }

  byId('drrNextQ').onclick = () => { idx++; render(); };
  document.querySelectorAll('.role-btn').forEach(b => b.addEventListener('click', () => render(b.dataset.role)));

  fetch('./drill_bank.json').then(r => r.json()).then(data => {
    bank = data || [];
    byId('drrDrillScore').textContent = `Score: 0 / 0 (${bank.length} Qs)`;
    render('ALL');
  });
})();
