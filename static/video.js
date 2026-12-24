/* Subtitled Video workspace: upload -> background job -> edit -> burn -> download */
(function () {
  'use strict';
  const $ = id => document.getElementById(id);
  const LANG_LABELS = { yo: 'Yorùbá', ha: 'Hausa', ig: 'Igbo', pcm: 'Nigerian Pidgin', pd: 'Nigerian Pidgin', en: 'English', nupe: 'Nupe' };
  const STEP_ORDER = ['extracting', 'transcribing', 'translating', 'rendering'];
  const POLL_MS = 700;
  const PREP_LIMIT_MS = 15 * 60 * 1000;

  const vstate = {
    file: null,
    objectUrl: null,
    job: null,
    pollTimer: null,
    pollStart: 0,
    busy: false,
  };

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  }
  function fmtTime(t) {
    const v = Math.max(0, Number(t) || 0);
    const m = Math.floor(v / 60);
    const s = v - m * 60;
    return `${m}:${s.toFixed(1).padStart(4, '0')}`;
  }
  function srtTime(t) {
    let ms = Math.round(Math.max(0, Number(t) || 0) * 1000);
    const h = Math.floor(ms / 3600000); ms -= h * 3600000;
    const m = Math.floor(ms / 60000); ms -= m * 60000;
    const s = Math.floor(ms / 1000); ms -= s * 1000;
    const p = (n, w = 2) => String(n).padStart(w, '0');
    return `${p(h)}:${p(m)}:${p(s)},${p(ms, 3)}`;
  }

  /* ---------- mode switch (Content kit / Subtitled video) ---------- */
  const modeTabs = Array.from(document.querySelectorAll('.mode-tab'));
  const modePanels = { kit: $('modeKit'), video: $('modeVideo') };
  function setMode(mode, focus) {
    modeTabs.forEach(tab => {
      const on = tab.dataset.mode === mode;
      tab.setAttribute('aria-selected', on ? 'true' : 'false');
      tab.tabIndex = on ? 0 : -1;
      if (on && focus) tab.focus();
    });
    Object.entries(modePanels).forEach(([key, panel]) => {
      if (panel) panel.hidden = key !== mode;
    });
    try { history.replaceState(null, '', mode === 'video' ? '#video' : location.pathname); } catch (e) {}
  }
  modeTabs.forEach((tab, i) => {
    tab.addEventListener('click', () => setMode(tab.dataset.mode));
    tab.addEventListener('keydown', e => {
      if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
      e.preventDefault();
      const next = modeTabs[(i + (e.key === 'ArrowRight' ? 1 : -1) + modeTabs.length) % modeTabs.length];
      setMode(next.dataset.mode, true);
    });
  });
  document.querySelectorAll('.top-links a[href="#studio"]').forEach(a => {
    a.addEventListener('click', () => setMode('kit'));
  });
  if (location.hash === '#video') {
    setMode('video');
    if (window.showView) window.showView('workspace');
  }

  /* ---------- workflow steps ---------- */
  const TOOL_STEP_ORDER = ['upload', 'review', 'render'];
  function updateToolSteps(active) {
    const activeIdx = TOOL_STEP_ORDER.indexOf(active);
    document.querySelectorAll('#videoSteps li').forEach(li => {
      const idx = TOOL_STEP_ORDER.indexOf(li.dataset.step);
      li.classList.toggle('is-done', activeIdx > idx);
      li.classList.toggle('is-active', activeIdx === idx);
    });
  }
  updateToolSteps('upload');

  /* ---------- preflight health ---------- */
  let healthOk = true;
  async function loadHealth() {
    const note = $('videoHealthNote');
    try {
      const res = await fetch('/api/video/health');
      const data = await res.json();
      if (!data.ok) {
        healthOk = false;
        const missing = (data.media && data.media.missing) || [];
        const hint = (data.media && data.media.install_hint) || '';
        note.hidden = false;
        note.innerHTML = `<b>Video tooling is not ready on this machine.</b><br>Missing: ${esc(missing.join(', ') || 'bundled fonts')}.<br>${esc(hint)}`;
        $('videoGo').disabled = true;
      } else {
        healthOk = true;
        note.hidden = true;
        updateGo();
      }
      if (data.limits) {
        const mins = Math.round(data.limits.max_seconds / 60 * 10) / 10;
        $('videoLimitNote').textContent = `Max ${data.limits.max_mb} MB · ${mins} min`;
      }
      if (data.llm_configured === false) {
        healthOk = false;
        note.hidden = false;
        note.textContent = 'Translation is not configured on this server yet. Please try again later.';
        $('videoGo').disabled = true;
      }
    } catch (e) {
      healthOk = false;
      note.hidden = false;
      note.textContent = 'Could not check video tooling on the server: ' + e.message;
    }
  }

  /* ---------- file picking ---------- */
  const drop = $('videoDrop');
  const fileInput = $('videoFile');
  function onPick(file) {
    if (!file) return;
    vstate.file = file;
    if (vstate.objectUrl) URL.revokeObjectURL(vstate.objectUrl);
    vstate.objectUrl = URL.createObjectURL(file);
    $('videoInputPreview').src = vstate.objectUrl;
    $('videoPlayer').classList.add('on');
    $('videoFileTag').textContent = `${file.name} · ${(file.size / 1048576).toFixed(1)} MB`;
    $('videoDropMain').textContent = 'Choose a different video';
    $('videoStatus').textContent = '';
    updateGo();
  }
  fileInput.addEventListener('change', () => onPick(fileInput.files && fileInput.files[0]));
  ['dragenter', 'dragover'].forEach(ev => drop.addEventListener(ev, e => {
    e.preventDefault(); drop.classList.add('over');
  }));
  ['dragleave', 'drop'].forEach(ev => drop.addEventListener(ev, e => {
    e.preventDefault(); drop.classList.remove('over');
  }));
  drop.addEventListener('drop', e => {
    const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (f) onPick(f);
  });

  function updateGo() {
    $('videoGo').disabled = !(healthOk && vstate.file && !vstate.busy);
  }

  /* ---------- job polling ---------- */
  function stopPoll() {
    if (vstate.pollTimer) { clearTimeout(vstate.pollTimer); vstate.pollTimer = null; }
  }
  function setProgressUI(job) {
    const status = job.status;
    const stepIndex = STEP_ORDER.indexOf(status === 'review' || status === 'done' ? 'rendering' : status);
    document.querySelectorAll('#videoProgressCard .load-step').forEach(el => {
      const idx = STEP_ORDER.indexOf(el.dataset.vstep);
      el.classList.toggle('active', idx === stepIndex && status !== 'review' && status !== 'done');
      el.classList.toggle('done', stepIndex >= 0 && idx < stepIndex || status === 'review' || status === 'done');
    });
    const pct = Math.max(0, Math.min(100, Math.round(Number(job.progress) || 0)));
    const ring = $('videoProgressRing');
    if (ring) {
      const circumference = 2 * Math.PI * 50;
      ring.style.strokeDasharray = String(circumference);
      ring.style.strokeDashoffset = String(circumference * (1 - pct / 100));
    }
    if ($('videoProgressPct')) $('videoProgressPct').textContent = `${pct}%`;
    const bar = $('videoProgressBar');
    if (bar) {
      bar.setAttribute('aria-valuenow', String(pct));
      bar.setAttribute('aria-valuetext', `${pct}%`);
    }
    $('videoProgressMsg').textContent = job.message || '';
    $('videoProgressLang').textContent = LANG_LABELS[job.target_lang] || job.target_lang;
    $('videoProgressTitle').textContent = status === 'rendering' ? 'Burning subtitles into your video' : 'Working through your video';
    updateToolSteps(status === 'rendering' ? 'render' : 'review');
  }
  function showOnly(which) {
    $('videoEmptyState').hidden = which !== 'empty';
    $('videoErrorState').hidden = which !== 'error';
    $('videoProgressCard').hidden = which !== 'progress';
    $('videoReview').hidden = which !== 'review';
    $('videoDone').hidden = which !== 'done';
    if (which === 'empty' || which === 'error') updateToolSteps('upload');
    else if (which === 'progress') updateToolSteps('review');
    else if (which === 'review') updateToolSteps('review');
    else if (which === 'done') updateToolSteps('render');
  }
  function showError(msg) {
    stopPoll();
    vstate.busy = false;
    updateGo();
    $('videoErrorMessage').textContent = msg;
    showOnly('error');
  }

  async function pollJob(jobId) {
    let job;
    try {
      const res = await fetch(`/api/video/jobs/${jobId}`);
      const data = await res.json();
      if (!res.ok || !data.ok) {
        showError(data.error || `Server returned ${res.status}`);
        return;
      }
      job = data.job;
    } catch (e) {
      showError('Lost connection to the server: ' + e.message);
      return;
    }
    vstate.job = job;
    if (job.status === 'error') {
      showError(job.error || job.message || 'Video processing failed.');
      return;
    }
    if (job.status === 'review') {
      stopPoll();
      vstate.busy = false;
      updateGo();
      renderReview(job);
      return;
    }
    if (job.status === 'done') {
      stopPoll();
      vstate.busy = false;
      updateGo();
      renderDone(job);
      return;
    }
    showOnly('progress');
    setProgressUI(job);
    if (Date.now() - vstate.pollStart > PREP_LIMIT_MS) {
      showError('This is taking longer than expected. Check the server log and try a shorter clip.');
      return;
    }
    vstate.pollTimer = setTimeout(() => pollJob(jobId), POLL_MS);
  }

  /* ---------- start prepare ---------- */
  $('videoGo').addEventListener('click', async () => {
    if (!vstate.file || vstate.busy) return;
    vstate.busy = true;
    updateGo();
    $('videoStatus').textContent = '';
    $('videoStatus').classList.remove('err');
    vstate.pollStart = Date.now();
    showOnly('progress');
    setProgressUI({
      status: 'queued', progress: 2, message: 'Uploading video…',
      target_lang: $('videoTarget').value,
    });

    const fd = new FormData();
    fd.append('video', vstate.file);
    fd.append('target_lang', $('videoTarget').value);
    fd.append('position', $('videoPosition').value);
    fd.append('box', $('videoBox').checked ? '1' : '0');
    try {
      const res = await fetch('/api/video/jobs', { method: 'POST', body: fd });
      let data = {};
      try { data = await res.json(); } catch (_) {}
      if (!res.ok || !data.ok) {
        showError(data.error || `Upload failed (HTTP ${res.status}).`);
        return;
      }
      vstate.job = data.job;
      pollJob(data.job_id);
    } catch (e) {
      showError('Upload failed: ' + e.message + '. Check your connection and file size.');
    }
  });

  /* ---------- review / editable subtitle rows ---------- */
  function rowTemplate(item, index) {
    const row = document.createElement('div');
    row.className = 'sub-row';
    row.dataset.index = String(index);
    row.innerHTML = `
      <span class="sub-num" aria-hidden="true">${index + 1}</span>
      <div class="sub-times">
        <label class="sub-time-label">Start
          <input class="sub-start" type="number" min="0" step="0.01" inputmode="decimal" aria-label="Subtitle ${index + 1} start time in seconds">
        </label>
        <label class="sub-time-label">End
          <input class="sub-end" type="number" min="0" step="0.01" inputmode="decimal" aria-label="Subtitle ${index + 1} end time in seconds">
        </label>
      </div>
      <textarea class="sub-text" rows="2" aria-label="Subtitle ${index + 1} text"></textarea>
      <button class="icon-btn sub-del" type="button" aria-label="Remove subtitle ${index + 1}" title="Remove line">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg>
      </button>`;
    row.querySelector('.sub-start').value = Number(item.start || 0).toFixed(2);
    row.querySelector('.sub-end').value = Number(item.end || 0).toFixed(2);
    row.querySelector('.sub-text').value = item.text || '';
    row.querySelector('.sub-del').addEventListener('click', () => {
      row.remove();
      renumberRows();
      refreshReviewSrt();
    });
    row.querySelectorAll('input, textarea').forEach(el => {
      el.addEventListener('input', refreshReviewSrt);
    });
    return row;
  }
  function renumberRows() {
    $('subtitleList').querySelectorAll('.sub-row').forEach((row, i) => {
      row.dataset.index = String(i);
      const num = row.querySelector('.sub-num');
      if (num) num.textContent = String(i + 1);
    });
  }
  function readRows() {
    const rows = Array.from($('subtitleList').querySelectorAll('.sub-row'));
    const out = [];
    for (let i = 0; i < rows.length; i++) {
      const startEl = rows[i].querySelector('.sub-start');
      const endEl = rows[i].querySelector('.sub-end');
      const textEl = rows[i].querySelector('.sub-text');
      const text = textEl.value.replace(/\r\n?/g, '\n').split('\n')
        .map(ln => ln.replace(/\s+/g, ' ').trim()).filter(Boolean).join('\n');
      const start = parseFloat(startEl.value);
      const end = parseFloat(endEl.value);
      if (!text) continue;
      if (!isFinite(start) || !isFinite(end)) {
        throw new Error(`Line ${i + 1}: start and end must be numbers.`);
      }
      if (start < 0) throw new Error(`Line ${i + 1}: start time cannot be negative.`);
      if (end <= start) throw new Error(`Line ${i + 1}: end time must be after the start time.`);
      out.push({ start, end, text });
    }
    if (!out.length) throw new Error('Add at least one subtitle line before burning.');
    const sorted = out.map((c, i) => ({ ...c, n: i + 1 })).sort((a, b) => a.start - b.start);
    for (let i = 1; i < sorted.length; i++) {
      if (sorted[i].start < sorted[i - 1].end - 0.001) {
        throw new Error(`Line ${sorted[i].n} overlaps line ${sorted[i - 1].n}. Adjust the start or end times so lines don't overlap.`);
      }
    }
    return sorted.map(({ start, end, text }) => ({ start, end, text }));
  }
  function refreshReviewSrt() {
    const link = $('videoSrtReview');
    if (!link) return;
    try {
      const rows = readRows();
      const blocks = rows.map((r, i) => `${i + 1}\n${srtTime(r.start)} --> ${srtTime(r.end)}\n${r.text}\n`);
      const blob = new Blob([blocks.join('\n')], { type: 'text/plain;charset=utf-8' });
      if (link._blobUrl) URL.revokeObjectURL(link._blobUrl);
      link._blobUrl = URL.createObjectURL(blob);
      link.href = link._blobUrl;
    } catch (_) { /* leave the last valid link */ }
  }

  function renderReview(job) {
    showOnly('review');
    $('videoBadge').textContent = `${LANG_LABELS[job.target_lang] || job.target_lang} subtitles`;
    const detected = job.detected_language ? `Detected: ${LANG_LABELS[job.detected_language] || job.detected_language}` : 'Detected: —';
    $('videoMeta').textContent = `${job.width}×${job.height} · ${fmtTime(job.duration)} · ${detected}`;
    const list = $('subtitleList');
    list.innerHTML = '';
    job.subtitles.forEach((item, i) => list.appendChild(rowTemplate(item, i)));
    $('videoReviewError').textContent = '';
    refreshReviewSrt();
    $('videoPosition').value = job.position || 'bottom';
    $('videoBox').checked = job.box !== false;
    $('videoTarget').value = job.target_lang;
    $('videoTarget').disabled = true;
    $('videoReview').scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  $('videoAddLine').addEventListener('click', () => {
    if (!vstate.job) return;
    const rows = Array.from($('subtitleList').querySelectorAll('.sub-row'));
    let start = 0;
    if (rows.length) {
      const lastStart = parseFloat(rows[rows.length - 1].querySelector('.sub-start').value) || 0;
      const lastEnd = parseFloat(rows[rows.length - 1].querySelector('.sub-end').value) || 0;
      start = Math.max(lastEnd, lastStart);
    }
    const dur = Number(vstate.job.duration) || 0;
    const end = Math.min(dur || start + 2, start + 2);
    const row = rowTemplate({ start: Math.min(start, Math.max(0, dur - 0.5)), end: Math.max(end, start + 0.5), text: '' }, rows.length);
    $('subtitleList').appendChild(row);
    row.querySelector('.sub-text').focus();
    refreshReviewSrt();
  });

  /* ---------- burn subtitles ---------- */
  $('videoBurn').addEventListener('click', async () => {
    if (!vstate.job || vstate.busy) return;
    const errEl = $('videoReviewError');
    errEl.textContent = '';
    let cues;
    try {
      cues = readRows();
    } catch (e) {
      errEl.textContent = e.message;
      return;
    }
    vstate.busy = true;
    $('videoBurn').disabled = true;
    const payload = {
      subtitles: cues,
      position: $('videoPosition').value,
      box: $('videoBox').checked,
    };
    try {
      const res = await fetch(`/api/video/jobs/${vstate.job.id}/render`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      let data = {};
      try { data = await res.json(); } catch (_) {}
      if (!res.ok || !data.ok) {
        errEl.textContent = data.error || `Could not start rendering (HTTP ${res.status}).`;
        vstate.busy = false;
        $('videoBurn').disabled = false;
        return;
      }
      vstate.pollStart = Date.now();
      showOnly('progress');
      $('videoProgressTitle').textContent = 'Burning subtitles into your video';
      setProgressUI(data.job);
      pollJob(vstate.job.id);
    } catch (e) {
      errEl.textContent = 'Could not start rendering: ' + e.message;
      vstate.busy = false;
      $('videoBurn').disabled = false;
    }
  });

  /* ---------- done ---------- */
  function renderDone(job) {
    showOnly('done');
    vstate.busy = false;
    $('videoBurn').disabled = false;
    $('videoDoneBadge').textContent = `${LANG_LABELS[job.target_lang] || job.target_lang} subtitles`;
    $('videoDoneMeta').textContent = `${job.width}×${job.height} · ${fmtTime(job.duration)} · H.264/AAC MP4`;
    const preview = $('videoResult');
    preview.src = `${job.video_url}?t=${Date.now()}`;
    $('videoDownloadMp4').href = job.mp4_url;
    $('videoDownloadSrt').href = job.srt_url;
    $('videoResult').scrollIntoView({ behavior: 'smooth', block: 'center' });
  }

  $('videoNew').addEventListener('click', () => {
    stopPoll();
    vstate.job = null;
    vstate.busy = false;
    vstate.file = null;
    if (vstate.objectUrl) { URL.revokeObjectURL(vstate.objectUrl); vstate.objectUrl = null; }
    const preview = $('videoInputPreview');
    preview.removeAttribute('src');
    preview.load();
    $('videoResult').removeAttribute('src');
    $('videoResult').load();
    $('videoPlayer').classList.remove('on');
    $('videoFileTag').textContent = '';
    $('videoDropMain').textContent = 'Drop a video, or click to browse';
    fileInput.value = '';
    $('videoTarget').disabled = false;
    $('videoBurn').disabled = false;
    $('videoReviewError').textContent = '';
    $('videoStatus').textContent = '';
    $('subtitleList').innerHTML = '';
    showOnly('empty');
    updateGo();
    $('videoDrop').scrollIntoView({ behavior: 'smooth', block: 'center' });
  });

  /* ---------- init ---------- */
  showOnly('empty');
  loadHealth();
})();
