const $ = id => document.getElementById(id);

const state = {
  busy: false,
  file: null,
  objectUrl: null,
  last: null,
  activeTab: 'transcript',
  transcriptSource: 'cleaned',
  translationKey: 'en',
  translations: {},
  timers: [],
};

const PLATFORM_LABELS = {
  tiktok: 'TikTok',
  instagram: 'Instagram',
  youtube: 'YouTube Shorts',
  x: 'X (Twitter)',
  whatsapp: 'WhatsApp Status',
};
const PLATFORM_ORDER = ['tiktok', 'instagram', 'youtube', 'x', 'whatsapp'];
const TR_LABELS = {
  en: 'English',
  ha: 'Hausa',
  yo: 'Yorùbá',
  ig: 'Igbo',
  pcm: 'Pidgin',
  nupe: 'Nupe',
};
const TR_ORDER = ['en', 'ha', 'yo', 'ig', 'pcm', 'nupe'];

const ICONS = {
  tiktok: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M14 4v10.5a4 4 0 1 1-3-3.87M14 4c.4 2.4 2 4 4.5 4.2"/></svg>',
  instagram: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><path d="M17.5 6.5h.01"/></svg>',
  youtube: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="2.5" y="5" width="19" height="14" rx="4"/><path d="M10 9.5l5 2.5-5 2.5z" fill="currentColor" stroke="none"/></svg>',
  x: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><path d="M4 4l16 16M20 4L4 20"/></svg>',
  whatsapp: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M20.5 11.8a8.5 8.5 0 0 1-12.6 7.4L3.5 20.5l1.3-4.3A8.5 8.5 0 1 1 20.5 11.8Z"/><path d="M8.5 9.2c.2 2.5 2.2 4.5 4.7 4.8"/></svg>',
  generic: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l1.7 4.3L18 9l-4.3 1.7L12 15l-1.7-4.3L6 9l4.3-1.7zM19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z"/></svg>',
  chevron: '<svg class="plan-chevron" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6"/></svg>',
  sun: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>',
  moon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8Z"/></svg>',
};

function platformKey(name) {
  const n = String(name || '').toLowerCase();
  if (n.includes('tiktok')) return 'tiktok';
  if (n.includes('insta')) return 'instagram';
  if (n.includes('you')) return 'youtube';
  if (n === 'x' || n.includes('twitter')) return 'x';
  if (n.includes('whats')) return 'whatsapp';
  return 'generic';
}
function platformIcon(key) {
  const icon = ICONS[key] || ICONS.generic;
  return `<span class="platform-icon" aria-hidden="true">${icon}</span>`;
}
function esc(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}
function fmt(n) {
  return (n == null ? '–' : Number(n).toFixed(1)) + 's';
}

/* ---------- theme ---------- */
function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  try { localStorage.setItem('naijascribe-theme', theme); } catch (e) {}
  $('themeIcon').innerHTML = theme === 'dark' ? ICONS.sun : ICONS.moon;
  $('themeToggle').setAttribute('aria-label', theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode');
}
$('themeToggle').addEventListener('click', () => {
  applyTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark');
});
applyTheme(document.documentElement.dataset.theme || 'light');

/* ---------- landing <-> workspace ---------- */
function showView(view) {
  const workspace = $('workspace');
  const landing = $('landing');
  if (!workspace || !landing) return;
  const openWorkspace = view === 'workspace';
  landing.hidden = openWorkspace;
  workspace.hidden = !openWorkspace;
  if (!openWorkspace) {
    try { history.replaceState(null, '', location.pathname); } catch (e) {}
  }
  window.scrollTo({ top: 0, left: 0, behavior: 'instant' });
}
['openStudio', 'openStudioBottom'].forEach(id => {
  const btn = $(id);
  if (btn) btn.addEventListener('click', () => showView('workspace'));
});
if ($('backHome')) $('backHome').addEventListener('click', () => showView('landing'));

/* ---------- clipboard + download ---------- */
async function copyToClipboard(text, btn) {
  let ok = false;
  try {
    await navigator.clipboard.writeText(text);
    ok = true;
  } catch (e) {
    try {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      ok = document.execCommand('copy');
      ta.remove();
    } catch (_) {}
  }
  if (btn) {
    if (!btn.dataset.original) btn.dataset.original = btn.textContent.trim();
    btn.textContent = ok ? 'Copied' : 'Copy failed';
    btn.classList.toggle('copied', ok);
    clearTimeout(btn._timer);
    btn._timer = setTimeout(() => {
      btn.textContent = btn.dataset.original;
      btn.classList.remove('copied');
    }, 1500);
  }
  return ok;
}
function downloadText(filename, text) {
  const blob = new Blob([text], { type: 'text/plain;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/* ---------- collapsible text clamping ---------- */
function refreshClamp(textEl, moreBtn, shellEl) {
  if (!textEl || !textEl.offsetParent) return;
  const expanded = textEl.dataset.expanded === '1';
  textEl.classList.add('clamped');
  textEl.classList.remove('expanded');
  const needs = textEl.scrollHeight > textEl.clientHeight + 4;
  if (!needs) {
    textEl.classList.remove('clamped', 'expanded');
    shellEl.classList.remove('is-clamped', 'expanded');
    moreBtn.hidden = true;
    return;
  }
  textEl.classList.toggle('expanded', expanded);
  shellEl.classList.add('is-clamped');
  shellEl.classList.toggle('expanded', expanded);
  moreBtn.hidden = false;
  moreBtn.textContent = expanded ? 'Show less' : 'Show more';
}
function setClampText(textEl, moreBtn, shellEl, text) {
  textEl.textContent = text || '';
  textEl.dataset.expanded = '0';
  textEl.classList.remove('clamped', 'expanded');
  shellEl.classList.remove('is-clamped', 'expanded');
  moreBtn.hidden = true;
  moreBtn.textContent = 'Show more';
  requestAnimationFrame(() => refreshClamp(textEl, moreBtn, shellEl));
}
$('transcriptMore').addEventListener('click', () => {
  const el = $('transcriptText');
  el.dataset.expanded = el.dataset.expanded === '1' ? '0' : '1';
  refreshClamp(el, $('transcriptMore'), $('transcriptShell'));
});
$('translationMore').addEventListener('click', () => {
  const el = $('translationText');
  el.dataset.expanded = el.dataset.expanded === '1' ? '0' : '1';
  refreshClamp(el, $('translationMore'), $('translationShell'));
});

/* ---------- tabs ---------- */
function selectTab(name, opts = {}) {
  state.activeTab = name;
  document.querySelectorAll('.section-tab').forEach(btn => {
    const on = btn.dataset.tab === name;
    btn.setAttribute('aria-selected', String(on));
    btn.tabIndex = on ? 0 : -1;
    if (on && opts.focus) btn.focus();
  });
  document.querySelectorAll('.tab-panel').forEach(panel => {
    const on = panel.id === 'panel-' + name;
    panel.classList.toggle('active', on);
    panel.hidden = !on;
  });
  if (name === 'transcript') refreshClamp($('transcriptText'), $('transcriptMore'), $('transcriptShell'));
  if (name === 'translations') refreshClamp($('translationText'), $('translationMore'), $('translationShell'));
}
document.querySelectorAll('.section-tab').forEach(btn => {
  btn.addEventListener('click', () => selectTab(btn.dataset.tab));
});
document.querySelector('.section-nav').addEventListener('keydown', e => {
  const tabs = [...document.querySelectorAll('.section-tab')];
  const idx = tabs.indexOf(document.activeElement);
  if (idx < 0) return;
  let next = null;
  if (e.key === 'ArrowDown' || e.key === 'ArrowRight') next = (idx + 1) % tabs.length;
  else if (e.key === 'ArrowUp' || e.key === 'ArrowLeft') next = (idx - 1 + tabs.length) % tabs.length;
  else if (e.key === 'Home') next = 0;
  else if (e.key === 'End') next = tabs.length - 1;
  if (next != null) {
    e.preventDefault();
    selectTab(tabs[next].dataset.tab, { focus: true });
  }
});

/* ---------- processing helpers ---------- */
function setLoadStep(step) {
  document.querySelectorAll('.load-step').forEach((el, i) => {
    el.classList.toggle('done', i < step);
    el.classList.toggle('active', i === step);
  });
}
function clearTimers() {
  state.timers.forEach(clearTimeout);
  state.timers = [];
}
function showLoading() {
  $('emptyState').hidden = true;
  $('errorState').hidden = true;
  $('resultWorkspace').hidden = true;
  $('loadingState').hidden = false;
  setLoadStep(0);
  clearTimers();
  state.timers.push(setTimeout(() => setLoadStep(1), 900));
  state.timers.push(setTimeout(() => setLoadStep(2), 4200));
  state.timers.push(setTimeout(() => setLoadStep(3), 7200));
}
function showError(message) {
  clearTimers();
  $('emptyState').hidden = true;
  $('loadingState').hidden = true;
  $('resultWorkspace').hidden = true;
  $('errorState').hidden = false;
  $('errorMessage').textContent = message || 'Something went wrong. Please try again.';
  $('status').textContent = message || '';
  $('status').classList.add('err');
}
function setBusy(on, msg) {
  state.busy = on;
  $('go').disabled = on;
  document.querySelectorAll('.sample').forEach(b => { b.disabled = on; });
  $('status').textContent = msg || '';
  $('status').classList.remove('err');
  if (on) showLoading();
  else clearTimers();
}

/* ---------- result sections ---------- */
function transcriptValue() {
  const d = state.last || {};
  return state.transcriptSource === 'raw' ? (d.raw || '') : (d.cleaned || d.raw || '');
}
function renderTranscript() {
  const d = state.last || {};
  const text = transcriptValue();
  const raw = state.transcriptSource === 'raw';
  $('btnCleaned').setAttribute('aria-pressed', String(!raw));
  $('btnRaw').setAttribute('aria-pressed', String(raw));
  $('transcriptSub').textContent = raw ? 'Raw Tok234 output before cleanup.' : 'Cleaned and punctuated by the agent.';
  setClampText($('transcriptText'), $('transcriptMore'), $('transcriptShell'), text || '(empty)');
  const words = text.trim() ? text.trim().split(/\s+/).length : 0;
  $('transcriptMeta').textContent = `${words} words · ${text.length} characters`;
}
$('btnCleaned').addEventListener('click', () => { state.transcriptSource = 'cleaned'; renderTranscript(); });
$('btnRaw').addEventListener('click', () => { state.transcriptSource = 'raw'; renderTranscript(); });
$('transcriptCopy').addEventListener('click', e => copyToClipboard(transcriptValue(), e.currentTarget));
$('transcriptDownload').addEventListener('click', () => {
  downloadText(`naijascribe-transcript-${state.transcriptSource}.txt`, transcriptValue());
});

function collectTranslations(d) {
  const tr = {};
  if (d.translations && typeof d.translations === 'object') {
    Object.keys(d.translations).forEach(k => {
      const v = d.translations[k];
      if (typeof v === 'string' && v.trim()) tr[k] = v.trim();
    });
  }
  if (d.english && !tr.en) tr.en = d.english;
  if (d.translation) {
    const map = {
      english: 'en', hausa: 'ha', yoruba: 'yo', igbo: 'ig',
      'nigerian pidgin': 'pcm', pidgin: 'pcm', nupe: 'nupe',
    };
    const code = d.target_lang || map[String(d.translation_language || '').toLowerCase()];
    if (code && !tr[code]) tr[code] = d.translation;
  }
  return tr;
}
function renderTranslationText() {
  const tr = state.translations;
  const text = tr[state.translationKey] || '';
  setClampText($('translationText'), $('translationMore'), $('translationShell'), text || 'No translation available.');
  const words = text.trim() ? text.trim().split(/\s+/).length : 0;
  $('translationMeta').textContent = text ? `${TR_LABELS[state.translationKey] || state.translationKey} · ${words} words · ${text.length} characters` : '';
}
function renderTranslations(d) {
  const tr = collectTranslations(d);
  state.translations = tr;
  const keys = TR_ORDER.filter(k => tr[k]);
  const pills = $('translationPills');
  if (!keys.length) {
    pills.innerHTML = '<span class="note">Translation unavailable — the LLM step did not run.</span>';
    $('translationCopy').disabled = true;
    $('translationDownload').disabled = true;
    setClampText($('translationText'), $('translationMore'), $('translationShell'), 'No translations were returned for this clip.');
    $('translationMeta').textContent = '';
    return;
  }
  $('translationCopy').disabled = false;
  $('translationDownload').disabled = false;
  const preferred = d.target_lang && d.target_lang !== 'en' && keys.includes(d.target_lang)
    ? d.target_lang
    : (keys.includes('en') ? 'en' : keys[0]);
  state.translationKey = keys.includes(state.translationKey) ? state.translationKey : preferred;
  if (d._newResult) state.translationKey = preferred;

  pills.innerHTML = keys.map(k =>
    `<button class="pill" type="button" role="tab" aria-selected="false" tabindex="-1" data-tr="${esc(k)}">${esc(TR_LABELS[k] || k)}</button>`
  ).join('');
  pills.querySelectorAll('.pill').forEach(btn => {
    btn.addEventListener('click', () => {
      state.translationKey = btn.dataset.tr;
      syncTranslationPills();
      renderTranslationText();
    });
  });
  pills.onkeydown = e => {
    const list = [...pills.querySelectorAll('.pill')];
    const idx = list.indexOf(document.activeElement);
    if (idx < 0) return;
    let next = null;
    if (e.key === 'ArrowRight' || e.key === 'ArrowDown') next = (idx + 1) % list.length;
    else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') next = (idx - 1 + list.length) % list.length;
    else if (e.key === 'Home') next = 0;
    else if (e.key === 'End') next = list.length - 1;
    if (next != null) {
      e.preventDefault();
      list[next].click();
      list[next].focus();
    }
  };
  $('tabCountTranslations').textContent = keys.length;
  syncTranslationPills();
  renderTranslationText();
}
function syncTranslationPills() {
  document.querySelectorAll('#translationPills .pill').forEach(btn => {
    const on = btn.dataset.tr === state.translationKey;
    btn.setAttribute('aria-selected', String(on));
    btn.tabIndex = on ? 0 : -1;
  });
}
$('translationCopy').addEventListener('click', e => {
  copyToClipboard(state.translations[state.translationKey] || '', e.currentTarget);
});
$('translationDownload').addEventListener('click', () => {
  const key = state.translationKey;
  downloadText(`naijascribe-translation-${key}.txt`, state.translations[key] || '');
});

function renderCaptions(d) {
  const plat = d.platforms || {};
  const keys = PLATFORM_ORDER.filter(k => plat[k] && (plat[k].caption || (plat[k].hashtags || []).length));
  $('tabCountCaptions').textContent = keys.length || '';
  const box = $('platforms');
  if (!keys.length) {
    box.innerHTML = '<p class="caption-empty">No platform captions were returned for this clip.</p>';
    return;
  }
  box.innerHTML = keys.map(k => {
    const p = plat[k];
    const tags = (p.hashtags || []).map(t => `<span class="tag">${esc(t)}</span>`).join('');
    return `<article class="caption-card">
      <div class="caption-top">
        <span class="platform-name">${platformIcon(k)} ${esc(PLATFORM_LABELS[k] || k)}</span>
        <button class="btn small" type="button" data-copy-platform="${esc(k)}">Copy</button>
      </div>
      <p class="caption-text">${esc(p.caption || '')}</p>
      <div class="tags">${tags}</div>
    </article>`;
  }).join('');
  box.querySelectorAll('[data-copy-platform]').forEach(btn => {
    btn.addEventListener('click', () => {
      const p = (state.last.platforms || {})[btn.dataset.copyPlatform] || {};
      copyToClipboard(`${p.caption || ''}\n${(p.hashtags || []).join(' ')}`.trim(), btn);
    });
  });
}

function renderPlan(d) {
  const items = d.calendar || [];
  $('tabCountPlan').textContent = items.length || '';
  const box = $('cal');
  if (!items.length) {
    box.innerHTML = '<p class="caption-empty">No posting plan was returned for this clip.</p>';
    return;
  }
  box.innerHTML = items.map((x, i) => {
    const key = platformKey(x.platform);
    return `<details class="plan-item"${i === 0 ? ' open' : ''}>
      <summary>
        <span class="plan-day">${esc(x.day || '')}</span>
        <span class="plan-platform">${platformIcon(key)} ${esc(x.platform || '')}</span>
        <span class="plan-action">${esc(x.post || '')}</span>
        ${ICONS.chevron}
      </summary>
      <div class="plan-detail">
        ${x.format ? `<span class="format-chip">${esc(x.format)}</span>` : ''}
        <p>${esc(x.post || '')}</p>
      </div>
    </details>`;
  }).join('');
}

function buildKitText() {
  const d = state.last;
  if (!d) return '';
  const lines = ['NaijaScribe — content kit'];
  if (d.detected_language) lines.push(`Language: ${d.detected_language}`);
  lines.push('', '— RAW TRANSCRIPT —', d.raw || '');
  lines.push('', '— CLEANED TRANSCRIPT —', d.cleaned || '');
  const tr = collectTranslations(d);
  TR_ORDER.forEach(k => {
    if (tr[k]) lines.push('', `— TRANSLATION (${TR_LABELS[k] || k}) —`, tr[k]);
  });
  lines.push('', '— PLATFORM CAPTIONS —');
  const plat = d.platforms || {};
  PLATFORM_ORDER.forEach(k => {
    const p = plat[k];
    if (p && (p.caption || (p.hashtags || []).length)) {
      lines.push('', `${PLATFORM_LABELS[k] || k}:`, p.caption || '', (p.hashtags || []).join(' '));
    }
  });
  lines.push('', '— 7-DAY POSTING PLAN —');
  (d.calendar || []).forEach(x => {
    const meta = [x.day, x.platform, x.format].filter(Boolean).join(' · ');
    lines.push(`${meta}: ${x.post || ''}`);
  });
  return lines.join('\n').trim();
}
function copyAllKit(btn) {
  copyToClipboard(buildKitText(), btn);
}
$('copyAllTop').addEventListener('click', e => copyAllKit(e.currentTarget));
$('copyAllCaptions').addEventListener('click', e => copyAllKit(e.currentTarget));

function render(d) {
  if (!d || !d.ok) {
    setBusy(false, '');
    showError((d && d.stage ? `[${d.stage}] ` : '') + ((d && (d.error || d.message)) || 'Something went wrong.'));
    return;
  }
  d._newResult = true;
  state.last = d;
  state.transcriptSource = 'cleaned';
  $('emptyState').hidden = true;
  $('loadingState').hidden = true;
  $('errorState').hidden = true;
  $('resultWorkspace').hidden = false;

  $('detectedBadge').textContent = d.detected_language || d.lang || 'Unknown language';
  $('detailStatus').textContent = d.llm_used ? 'Complete' : 'Partial (fallback)';
  $('detailModel').textContent = (d.size || '—') + ' model';
  $('detailAsr').textContent = fmt(d.asr_seconds);
  $('detailAgent').textContent = d.llm_used ? fmt(d.llm_seconds) : 'Not used';
  $('detailLang').textContent = d.detected_language || d.lang || '—';
  $('detailCleanup').textContent = d.llm_used ? 'LLM cleaned' : 'Raw fallback';
  if (d.llm_error) $('detailCleanup').title = d.llm_error;

  renderTranscript();
  renderTranslations(d);
  renderCaptions(d);
  renderPlan(d);
  selectTab('transcript');

  setBusy(false, '');
  $('status').textContent = '';
  document.querySelectorAll('.load-step').forEach(el => { el.classList.remove('active'); el.classList.add('done'); });
  $('results').scrollIntoView({ behavior: 'smooth', block: 'start' });
}

async function post(url, body) {
  try {
    const r = await fetch(url, { method: 'POST', body });
    if (!r.ok) {
      showError('Server error ' + r.status);
      return;
    }
    render(await r.json());
  } catch (e) {
    showError('Network error: ' + e.message);
  }
}

/* ---------- input ---------- */
function pickFile(f) {
  if (!f) return;
  state.file = f;
  if (state.objectUrl) URL.revokeObjectURL(state.objectUrl);
  state.objectUrl = URL.createObjectURL(f);
  $('audioEl').src = state.objectUrl;
  $('player').classList.add('on');
  $('filetag').textContent = f.name + ' · ' + (f.size / 1024 > 1024 ? (f.size / 1048576).toFixed(1) + ' MB' : Math.round(f.size / 1024) + ' KB');
  $('dropMain').textContent = f.name;
  $('dropSub').textContent = 'Ready. Pick languages or keep auto-detect, then hit Transcribe.';
}
$('audio').addEventListener('change', e => pickFile(e.target.files[0]));
const drop = $('drop');
['dragenter', 'dragover'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add('over'); }));
['dragleave', 'drop'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.remove('over'); }));
drop.addEventListener('drop', e => { if (e.dataTransfer.files[0]) pickFile(e.dataTransfer.files[0]); });

$('go').addEventListener('click', () => {
  if (!state.file) {
    $('status').textContent = 'Choose a voice note or video first — or try a sample below.';
    $('status').classList.add('err');
    return;
  }
  const fd = new FormData();
  fd.append('audio', state.file);
  fd.append('lang', $('lang').value);
  fd.append('size', $('size').value);
  fd.append('target_lang', $('targetLang').value);
  setBusy(true, 'Transcribing with Tok234 and asking the agent to clean it up…');
  post('/api/process', fd);
});

document.querySelectorAll('.sample').forEach(btn => {
  btn.addEventListener('click', () => {
    const which = btn.dataset.which;
    $('audioEl').src = '/api/sample_audio/' + which;
    $('player').classList.add('on');
    const label = which === 'yo' ? 'Yorùbá sample clip' : 'Nigerian Pidgin sample clip';
    $('filetag').textContent = label;
    $('dropMain').textContent = label;
    $('dropSub').textContent = 'Built-in public sample — safe to run even without a microphone.';
    const fd = new FormData();
    fd.append('which', which);
    fd.append('lang', $('lang').value === 'auto' ? which : $('lang').value);
    fd.append('size', $('size').value);
    fd.append('target_lang', $('targetLang').value);
    setBusy(true, which === 'yo' ? 'Transcribing the Yorùbá sample…' : 'Transcribing the Pidgin sample…');
    post('/api/sample', fd);
  });
});

window.addEventListener('resize', () => {
  if (!state.last) return;
  if (state.activeTab === 'transcript') refreshClamp($('transcriptText'), $('transcriptMore'), $('transcriptShell'));
  if (state.activeTab === 'translations') refreshClamp($('translationText'), $('translationMore'), $('translationShell'));
});
