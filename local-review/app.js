// Local-only UI: read one chosen export, start a job, then review/download the result.
// Generated text is inserted with textContent. Ticket HTML is never executed.
'use strict';
const $ = (id) => document.getElementById(id);
let token = '',
  current = null,
  polling = null,
  running = false,
  ready = false,
  mode = 'automatic',
  jobId = null,
  evidence = null,
  preview = null,
  saving = false;
async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: { 'X-Review-Token': token, ...(options.headers || {}) }
  });
  const data = await response.json();
  if (!response.ok) throw Error(data.error || 'The local request failed.');
  return data;
}
function controls() {
  const selectionLocked = running || saving || Boolean(evidence);
  $('start').disabled = !ready || selectionLocked || !$('ticket-file').files[0];
  $('manual-start').disabled = selectionLocked || !$('ticket-file').files[0] || !token;
  $('cancel-manual').hidden = !(running && mode === 'manual' && jobId);
  $('cancel-manual').disabled = saving;
  $('ticket-file').disabled = selectionLocked;
  $('read-images').disabled = selectionLocked;
  for (const control of $('manual-editor').querySelectorAll('input, select, textarea, button')) {
    control.disabled = saving;
  }
  $('confirm-draft').disabled = saving;
}
function fail(message) {
  $('error').textContent = message;
  $('error').hidden = false;
}
function list(id, entries) {
  $(id).replaceChildren();
  for (const text of entries) {
    const li = document.createElement('li');
    li.textContent = text;
    $(id).append(li);
  }
}
function statements(id, entries, empty) {
  $(id).replaceChildren();
  if (!entries.length && empty) return list(id, [empty]);
  for (const item of entries) {
    const li = document.createElement('li');
    li.textContent = item.text + ' (' + item.sources.join(', ') + ')';
    const quote = document.createElement('blockquote');
    quote.textContent = item.evidence;
    li.append(quote);
    $(id).append(li);
  }
}
function renderDraft(result) {
  $('copy-error').textContent = '';
  const draft = result.draft;
  $('draft-preview').hidden = !draft;
  $('legacy-draft').hidden = !!draft;
  if (!draft) {
    $('legacy-draft').textContent = result.markdown;
    return;
  }
  $('draft-title').textContent = draft.title;
  $('draft-body').textContent = draft.body;
  $('draft-source').hidden = !draft.source;
  $('source-issue').hidden = !!draft.source;
  const link = $('source-link');
  if (draft.source) {
    link.href = draft.source.url;
    link.textContent = 'Zendesk #' + draft.source.ticketId;
  } else {
    link.removeAttribute('href');
    link.textContent = '';
    $('source-issue').textContent = 'Source unavailable. ' + draft.sourceIssue;
  }
}
function render(result) {
  current = result;
  const s = result.summary;
  renderDraft(result);
  for (const details of $('review').querySelectorAll('details')) details.open = false;
  $('draft-evidence').hidden = !s.draftNote;
  if (s.draftNote) {
    $('draft-reference').textContent = s.draftNote.sources.join(', ');
    $('draft-excerpt').textContent = s.draftNote.evidence;
  }
  $('summary').textContent = s.summary;
  $('conclusion').textContent =
    s.conclusion + (s.conclusionSources.length ? ' (' + s.conclusionSources.join(', ') + ')' : '');
  $('resolution').textContent =
    'Resolution in the record: ' + s.resolutionStatus.replaceAll('_', ' ') + '.';
  statements('actions', s.actions, 'No supported actions were extracted.');
  statements('verification', s.verification, 'No explicit verification was recorded.');
  list('review-notes', s.reviewNotes || []);
  $('review-checks').hidden = !s.reviewNotes?.length;
  $('legacy-knowledge').hidden = !s.knowledge?.length;
  $('knowledge').replaceChildren();
  for (const item of s.knowledge || []) {
    const h = document.createElement('h4'),
      p = document.createElement('p'),
      source = document.createElement('p');
    h.textContent = item.heading;
    p.textContent = item.content;
    source.className = 'secondary';
    source.textContent = 'Evidence: ' + item.sources.join(', ');
    const quote = document.createElement('blockquote');
    quote.textContent = item.evidence;
    $('knowledge').append(h, p, source, quote);
  }
  $('open-questions').hidden = !s.openQuestions.length;
  list('questions', s.openQuestions);
  $('review-heading').textContent = 'Notion draft';
  $('manual-editor').hidden = true;
  $('manual-search').hidden = true;
  $('automatic-evidence').hidden = false;
  $('source-messages-label').textContent = 'Check cited messages';
  $('json').hidden = false;
  $('draft-actions').hidden = false;
  $('confirm-actions').hidden = true;
  renderEvidence(result);
  $('review').hidden = false;
}

function renderMessages(references) {
  const term = mode === 'manual' ? $('evidence-search').value.trim().toLowerCase() : '';
  const matches = references.filter((item) =>
    (item.id + ' ' + item.text).toLowerCase().includes(term)
  );
  const shown = mode === 'manual' ? matches.slice(0, 100) : matches;
  $('evidence-count').textContent =
    matches.length > shown.length
      ? 'Showing 100 of ' + matches.length + ' matches. Refine your search to see the rest.'
      : matches.length + (matches.length === 1 ? ' message' : ' messages');
  $('message-evidence').replaceChildren();
  for (const item of shown) {
    const h = document.createElement('h4'),
      p = document.createElement('p');
    h.textContent = item.id + ' · ' + item.visibility;
    p.textContent = item.text;
    p.className = 'source-message';
    $('message-evidence').append(h, p);
  }
}
function renderEvidence(result) {
  renderMessages(result.sourceReferences);
  $('image-notes').replaceChildren();
  for (const item of result.imageObservations) {
    const p = document.createElement('p');
    p.textContent = item.id + ' (unverified): ' + item.notes;
    $('image-notes').append(p);
  }
  $('images').hidden = !result.imageObservations.length;
  $('missing-images').hidden = !result.missingMedia.length;
  list(
    'missing-media',
    result.missingMedia.map((item) => (item.id ? item.id + ': ' : '') + item.reason)
  );
  $('coverage').textContent =
    result.sourceCommentCount +
    ' messages; ' +
    result.imagesAnalyzed +
    ' images read; ' +
    result.missingMedia.length +
    ' unavailable; ' +
    result.imagesSkippedByChoice +
    ' skipped by choice.';
}

function invalidatePreview() {
  preview = null;
  current = null;
  $('copy-error').textContent = '';
  $('draft-preview').hidden = true;
  $('legacy-draft').hidden = true;
  $('draft-actions').hidden = true;
  $('confirm-actions').hidden = true;
}

function renderManual(result) {
  evidence = result;
  invalidatePreview();
  $('review-heading').textContent = 'Review evidence manually';
  $('manual-editor').hidden = false;
  $('automatic-evidence').hidden = true;
  $('source-messages-label').textContent = 'Find supporting excerpts';
  $('manual-search').hidden = false;
  $('json').hidden = true;
  $('manual-state').value = 'unresolved';
  $('manual-support').hidden = false;
  $('manual-fix').hidden = true;
  for (const control of $('manual-editor').querySelectorAll('input, textarea')) {
    control.value = control.type === 'checkbox' ? 'on' : '';
    if (control.type === 'checkbox') control.checked = false;
  }
  $('manual-visual-label').hidden = !(
    result.imageObservations.length || result.missingMedia.length
  );
  $('manual-status').textContent = '';
  $('evidence-search').value = '';
  const link = $('manual-link');
  $('manual-source').hidden = !result.source;
  $('manual-source-issue').hidden = !!result.source;
  if (result.source) {
    link.href = result.source.url;
    link.textContent = 'Open original in Zendesk #' + result.source.ticketId;
  } else {
    link.removeAttribute('href');
    $('manual-source-issue').textContent = result.sourceIssue;
  }
  renderEvidence(result);
  $('review-evidence').open = true;
  $('source-messages').open = true;
  $('images').open = !!result.imageObservations.length;
  $('missing-images').open = !!result.missingMedia.length;
  $('review').hidden = false;
  $('review-heading').focus();
}

async function poll(id) {
  try {
    const job = await api('/api/jobs/' + id);
    if (jobId !== id) return;
    mode = job.mode || 'automatic';
    $('progress').textContent = job.stage;
    if (job.state === 'prepared') {
      running = false;
      renderManual(job.evidence);
      controls();
      return;
    }
    if (job.state === 'canceled') {
      clearJob();
      controls();
      $('manual-start').focus();
      return;
    }
    if (job.state === 'ready') {
      running = false;
      controls();
      render(job.result);
      return;
    }
    if (job.state === 'error') {
      running = false;
      controls();
      fail(job.error);
      return;
    }
    controls();
    polling = setTimeout(() => poll(id), mode === 'manual' ? 250 : 2000);
  } catch (error) {
    if (jobId !== id) return;
    running = false;
    controls();
    fail(error.message + ' Keep the server running and refresh to check this review.');
  }
}
$('ticket-file').addEventListener('change', controls);
function clearJob() {
  clearTimeout(polling);
  sessionStorage.removeItem('reviewJob');
  jobId = null;
  running = false;
  mode = 'automatic';
}

async function startReview(selectedMode) {
  $('error').hidden = true;
  $('review').hidden = true;
  clearJob();
  current = null;
  evidence = null;
  mode = selectedMode;
  running = true;
  controls();
  try {
    const file = $('ticket-file').files[0];
    if (!file || file.size > 60 * 1024 * 1024)
      throw Error('Choose a raw ticket export smaller than 60 MB.');
    let ticket;
    try {
      ticket = JSON.parse(await file.text());
    } catch {
      throw Error('This is not a valid JSON export. Choose the raw ticket file.');
    }
    const job = await api('/api/jobs', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ticket, readImages: $('read-images').checked, mode })
    });
    jobId = job.id;
    sessionStorage.setItem('reviewJob', job.id);
    clearTimeout(polling);
    await poll(job.id);
  } catch (error) {
    running = false;
    controls();
    fail(error.message);
  }
}
$('start').addEventListener('click', () => startReview('automatic'));
$('manual-start').addEventListener('click', () => startReview('manual'));
$('evidence-search').addEventListener('input', () => {
  if (mode === 'manual' && evidence) renderMessages(evidence.sourceReferences);
});

function manualRequest(action, data = {}) {
  return api('/api/jobs/' + jobId + '/' + action, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data)
  });
}
async function manualAction(action, data, handle) {
  const trigger = document.activeElement;
  saving = true;
  controls();
  $('error').hidden = true;
  $('manual-status').textContent = '';
  try {
    handle(await manualRequest(action, data));
    return true;
  } catch (error) {
    $('manual-status').textContent = error.message;
    if ($('review').hidden) fail(error.message);
    return false;
  } finally {
    saving = false;
    controls();
    if (trigger instanceof HTMLElement) trigger.focus();
  }
}
function reviewInput() {
  const state = $('manual-state').value;
  const result = {
    state,
    title: $('manual-title').value,
    body: $('manual-body').value,
    visual: $('manual-visual').checked
  };
  for (const role of state === 'documented' ? ['action', 'outcome'] : ['support']) {
    const id = $(role + '-id')
      .value.trim()
      .toUpperCase();
    const excerpt = $(role + '-excerpt').value;
    if (id || excerpt) result[role] = { id, excerpt };
  }
  return result;
}
$('manual-editor').addEventListener('input', () => {
  const documented = $('manual-state').value === 'documented';
  $('manual-support').hidden = documented;
  $('manual-fix').hidden = !documented;
  $('manual-status').textContent = '';
  invalidatePreview();
});
$('save-record').addEventListener('click', () =>
  manualAction('record', reviewInput(), () => {
    $('manual-status').textContent = 'Review record saved on this Mac.';
  })
);
$('prepare-preview').addEventListener('click', () => {
  invalidatePreview();
  const input = reviewInput();
  manualAction('preview', input, (result) => {
    preview = result.preview;
    renderDraft(result);
    $('confirm-draft').textContent =
      input.state === 'documented' ? 'Confirm fix draft' : 'Confirm unresolved draft';
    $('confirm-actions').hidden = false;
    $('manual-status').textContent =
      'Check that the draft follows from the evidence and contains no private details.';
  }).then((ok) => {
    if (ok) $('confirm-draft').focus();
  });
});
$('confirm-draft').addEventListener('click', () => {
  if (!preview) return;
  manualAction('confirm', { ...reviewInput(), preview }, (result) => {
    current = result;
    $('confirm-actions').hidden = true;
    $('draft-actions').hidden = false;
  }).then(() => {
    if (current) $('markdown').focus();
  });
});
$('cancel-manual').addEventListener('click', () =>
  manualAction('cancel', {}, (result) => {
    if (result.state === 'canceled') {
      clearJob();
      $('review').hidden = true;
      evidence = null;
    }
    $('progress').textContent =
      result.state === 'canceled' ? 'Review canceled' : 'Canceling review';
  })
);
async function updateHealth() {
  try {
    const health = await api('/api/status');
    ready = health.ready;
    $('health').textContent = health.message;
  } catch (error) {
    ready = false;
    $('health').textContent = error.message;
  }
  $('setup-link').hidden = ready;
  $('model-setup').hidden = ready;
  controls();
}
$('return-auto').addEventListener('click', () =>
  manualAction('cancel', {}, () => {
    clearJob();
    invalidatePreview();
    evidence = null;
    $('review').hidden = true;
    $('progress').textContent = '';
    void updateHealth();
  }).then((ok) => {
    if (ok) $('manual-start').focus();
  })
);
function download(content, filename, type) {
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([content], { type }));
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
$('markdown').addEventListener('click', () => {
  if (current) download(current.markdown, 'notion-draft.md', 'text/markdown');
});
$('json').addEventListener('click', () => {
  if (current) download(JSON.stringify(current, null, 2), 'processed.json', 'application/json');
});
$('copy').addEventListener('click', async () => {
  const draft = current;
  if (!draft) return;
  $('copy-error').textContent = '';
  try {
    await navigator.clipboard.writeText(draft.markdown);
  } catch {
    if (current === draft) {
      $('copy-error').textContent = 'Copy was blocked. Use Download Notion draft.';
    }
  }
});
(async () => {
  token = (await (await fetch('/api/session')).json()).token;
  controls();
  void updateHealth();
  const id = sessionStorage.getItem('reviewJob');
  if (id) {
    jobId = id;
    running = true;
    controls();
    await poll(id);
  }
})().catch((error) => fail(error.message));
