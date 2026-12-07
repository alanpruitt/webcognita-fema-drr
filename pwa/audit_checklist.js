(function initFieldAuditChecklist() {
  const KEY = 'webcognita_fema_drr_audit_v1';
  const ITEMS = [
    { id: 'c1', role: 'DRR-ADMIN', label: 'ICS-211 Check-In: Photo ID & Authority Having Jurisdiction (AHJ) affiliation verified.' },
    { id: 'c2', role: 'DRR-ADMIN', label: 'NIMS Qualification: Completed Position Task Book (PTB) / EOC Skillset verified for assigned role.' },
    { id: 'c3', role: 'EOC-OPS',   label: 'NIMS RTLT Typing: Crew staffing & equipment match requested Type capability (e.g., 44 CFR Part 208).' },
    { id: 'c4', role: 'PA-GRANT',  label: '44 CFR § 206.223(a): Written mission task order issued within designated area for event-caused work.' },
    { id: 'c5', role: 'PA-GRANT',  label: 'PAPPG & ICS-214: Daily Activity Log & equipment hour tracker issued prior to field deployment.' }
  ];

  let state = JSON.parse(localStorage.getItem(KEY) || '{"incident":"","unit":"","checked":{}}');
  const byId = id => document.getElementById(id);
  const main = byId('main');
  if (!main) return;

  const sec = document.createElement('section');
  sec.className = 'card';
  sec.setAttribute('aria-labelledby', 'audit-checklist-heading');
  sec.innerHTML = `<div class="row" style="margin-bottom:0.5rem;"><h2 id="audit-checklist-heading" style="margin:0;font-size:1.05rem;">Field Check-In (ICS-211) &amp; PA Audit Checklist</h2><span id="auditCount" class="badge">0 / ${ITEMS.length} Verified</span></div><div class="controls" style="margin-bottom:0.65rem;"><div class="field-group"><label for="auditIncident" class="field-label">Incident / Declaration Number</label><input id="auditIncident" type="text" placeholder="e.g., FEMA-4899-DR" value="${(state.incident||'').replace(/"/g, '&quot;')}" /></div><div class="field-group"><label for="auditUnit" class="field-label">Resource / Unit Identifier</label><input id="auditUnit" type="text" placeholder="e.g., USAR-TF1" value="${(state.unit||'').replace(/"/g, '&quot;')}" /></div></div><div id="auditList" style="display:grid;gap:0.45rem;"></div><div class="controls" style="margin-top:0.75rem;"><button id="auditExport" type="button">Export JSON Audit Log</button><button id="auditReset" type="button">Reset for Next Resource</button></div>`;
  main.insertBefore(sec, byId('results'));

  function save() {
    state.incident = byId('auditIncident').value.trim();
    state.unit = byId('auditUnit').value.trim();
    localStorage.setItem(KEY, JSON.stringify(state));
    const done = ITEMS.filter(x => state.checked[x.id]).length;
    byId('auditCount').textContent = `${done} / ${ITEMS.length} Verified`;
  }

  function render() {
    byId('auditList').innerHTML = ITEMS.map(it => `<label for="cb-${it.id}" style="display:flex;align-items:flex-start;gap:0.6rem;padding:0.5rem;border:1px solid var(--bdr);border-radius:8px;cursor:pointer;"><input id="cb-${it.id}" type="checkbox" data-id="${it.id}" ${state.checked[it.id] ? 'checked' : ''} style="min-block-size:24px;min-inline-size:24px;margin-top:2px;" /><span><span class="badge" style="margin-right:0.4rem;">${it.role}</span>${it.label}</span></label>`).join('');
    byId('auditList').querySelectorAll('input[type="checkbox"]').forEach(cb => cb.onchange = () => { state.checked[cb.dataset.id] = cb.checked; save(); });
    save();
  }

  byId('auditIncident').oninput = save;
  byId('auditUnit').oninput = save;
  byId('auditReset').onclick = () => { state = { incident: byId('auditIncident').value.trim(), unit: '', checked: {} }; byId('auditUnit').value = ''; render(); };
  byId('auditExport').onclick = () => {
    save();
    const payload = { standard: 'Webcognita-FEMA-DRR-Audit-v1', exported_utc: new Date().toISOString(), ...state, items: ITEMS.map(i => ({ ...i, verified: !!state.checked[i.id] })) };
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' }));
    a.download = `drr_audit_${(state.unit || 'resource').replace(/[^a-z0-9_-]/gi, '_')}_${Date.now()}.json`;
    a.click();
  };
  render();
})();
