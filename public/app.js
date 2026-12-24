(() => {
  'use strict';

  const $ = (sel) => document.querySelector(sel);
  const state = {
    config: null,
    user: null,
    view: 'browse',
    lessons: [],
    favorites: [],
    authTab: 'login',
  };

  const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  }[c]));

  const safeUrl = (v) => {
    const s = String(v || '').trim();
    return /^(https?:\/\/|\/uploads\/)/i.test(s) ? s : '';
  };

  async function api(path, options = {}) {
    const res = await fetch(path, { credentials: 'same-origin', ...options });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || 'Request failed (' + res.status + ')');
    return data;
  }

  function toast(message) {
    const el = $('#toast');
    el.textContent = message;
    el.hidden = false;
    clearTimeout(toast._timer);
    toast._timer = setTimeout(() => { el.hidden = true; }, 3600);
  }

  function openModal(id) {
    document.getElementById(id).hidden = false;
    document.body.style.overflow = 'hidden';
  }

  function closeModal(id) {
    document.getElementById(id).hidden = true;
    if (!document.querySelector('.modal-backdrop:not([hidden])')) {
      document.body.style.overflow = '';
    }
  }

  function formatDate(value) {
    if (!value) return '';
    const d = new Date(value);
    return isNaN(d.getTime()) ? String(value).slice(0, 10) : d.toLocaleDateString(undefined, {
      year: 'numeric', month: 'short', day: 'numeric',
    });
  }

  // ----------------------------------------------------------- Filter setup

  function optionList(items) {
    return items.map((v) => '<option value="' + esc(v) + '">' + esc(v) + '</option>').join('');
  }

  function setupFilters() {
    const f = state.config.filters;
    $('#filterGrade').innerHTML = '<option value="">All grades</option>' + optionList(f.grades);
    $('#filterSubject').innerHTML = '<option value="">All subjects</option>' + optionList(f.subjects);
    $('#filterCross').innerHTML = '<option value="">All connections</option>' + optionList(f.crossCurriculum);
    $('#uploadGrade').innerHTML = '<option value="">Select grade</option>' + optionList(f.grades);
    $('#uploadSubject').innerHTML = '<option value="">Select subject</option>' + optionList(f.subjects);
    $('#uploadCross').innerHTML = f.crossCurriculum.map((v, i) =>
      '<label><input type="checkbox" name="crossCurriculum" value="' + esc(v) + '" id="cross' + i + '">' + esc(v) + '</label>'
    ).join('');
    updateTopicSuggestions(f.topics || []);
  }

  function updateTopicSuggestions(extraTopics) {
    const set = new Set([...(state.config.filters.topics || []), ...extraTopics]);
    $('#topicSuggestions').innerHTML = [...set].filter(Boolean).map(
      (t) => '<option value="' + esc(t) + '"></option>'
    ).join('');
  }

  // --------------------------------------------------------------- Loading

  function filterParams() {
    return {
      q: $('#searchInput').value.trim(),
      grade: $('#filterGrade').value,
      subject: $('#filterSubject').value,
      topic: $('#filterTopic').value.trim(),
      cross: $('#filterCross').value,
    };
  }

  function hasFilters() {
    return Object.values(filterParams()).some(Boolean);
  }

  async function loadFavorites() {
    if (!state.user) { state.favorites = []; return; }
    try {
      const data = await api('/api/favorites');
      state.favorites = data.ids || [];
    } catch (_) {
      state.favorites = [];
    }
  }

  async function loadLessons() {
    const grid = $('#lessonGrid');
    const empty = $('#emptyState');
    $('#resultsCount').textContent = 'Loading lesson plans…';
    grid.innerHTML = '';
    empty.hidden = true;

    try {
      let items;
      if (state.view === 'mine') {
        if (!state.user) {
          $('#resultsCount').textContent = 'Sign in to see your lesson plans.';
          showEmpty('Sign in to see your plans', 'Your uploaded lesson plans appear here once you sign in.', false);
          return;
        }
        const data = await api('/api/my-listings');
        items = data.items || [];
      } else if (state.view === 'saved') {
        if (!state.user) {
          $('#resultsCount').textContent = 'Sign in to see saved plans.';
          showEmpty('Sign in to see saved plans', 'Save lesson plans with the bookmark button on any card.', false);
          return;
        }
        const data = await api('/api/listings');
        const favs = new Set(state.favorites);
        items = (data.items || []).filter((l) => favs.has(l.id));
      } else {
        const p = filterParams();
        const qs = new URLSearchParams(Object.entries(p).filter(([, v]) => v));
        const data = await api('/api/listings' + (qs.toString() ? '?' + qs : ''));
        items = data.items || [];
      }

      state.lessons = items;
      updateTopicSuggestions(items.map((l) => l.topic).filter(Boolean));
      renderCards(items);
      $('#resultsCount').textContent = items.length + (items.length === 1 ? ' lesson plan' : ' lesson plans');
      if (!items.length) {
        const filtered = state.view === 'browse' && hasFilters();
        showEmpty(
          filtered ? 'No matching lesson plans' : 'No lesson plans here yet',
          filtered ? 'Try clearing a filter or broadening your search.' : 'Upload a lesson plan to get started.',
          true
        );
      }
    } catch (err) {
      $('#resultsCount').textContent = '';
      showEmpty('Could not load lesson plans', err.message, false);
    }
  }

  function showEmpty(title, text, showUpload) {
    $('#emptyTitle').textContent = title;
    $('#emptyText').textContent = text;
    $('#emptyUploadBtn').hidden = !showUpload;
    $('#emptyState').hidden = false;
  }

  function renderCards(items) {
    const favs = new Set(state.favorites);
    $('#lessonGrid').innerHTML = items.map((l) => {
      const desc = (l.description || '').replace(/\s+/g, ' ').slice(0, 220);
      const cross = (l.crossCurriculum || []).map(
        (c) => '<span class="tag tag-cross">' + esc(c) + '</span>'
      ).join('');
      return '<article class="lesson-card" data-id="' + esc(l.id) + '" tabindex="0">' +
        '<div class="card-top">' +
          (l.subject ? '<span class="badge badge-subject">' + esc(l.subject) + '</span>' : '') +
          (l.grade ? '<span class="badge badge-grade">Grade ' + esc(l.grade) + '</span>' : '') +
          (safeUrl(l.fileUrl) ? '<span class="badge badge-file">📎 File</span>' : '') +
        '</div>' +
        '<h3>' + esc(l.title) + '</h3>' +
        '<p class="card-desc">' + esc(desc) + '</p>' +
        '<div class="tags">' +
          (l.topic ? '<span class="tag">' + esc(l.topic) + '</span>' : '') +
          cross +
        '</div>' +
        '<div class="card-meta">' +
          '<span>' + esc(l.author || 'Teacher') + (l.duration ? ' · ' + esc(l.duration) : '') + '</span>' +
          '<span>' + esc(formatDate(l.created)) + (favs.has(l.id) ? ' · ★' : '') + '</span>' +
        '</div>' +
      '</article>';
    }).join('');
  }

  // ----------------------------------------------------------- Detail modal

  function showDetail(id) {
    const l = state.lessons.find((x) => x.id === id);
    if (!l) return;
    const url = safeUrl(l.fileUrl);
    const isFav = state.favorites.includes(l.id);
    const isOwner = state.user && l.ownerId && String(l.ownerId) === String(state.user.id);
    const cross = (l.crossCurriculum || []).map(
      (c) => '<span class="tag tag-cross">' + esc(c) + '</span>'
    ).join('');

    $('#detailContent').innerHTML =
      '<div class="card-top">' +
        (l.subject ? '<span class="badge badge-subject">' + esc(l.subject) + '</span>' : '') +
        (l.grade ? '<span class="badge badge-grade">Grade ' + esc(l.grade) + '</span>' : '') +
        (l.duration ? '<span class="tag">' + esc(l.duration) + '</span>' : '') +
      '</div>' +
      '<h2 id="detailTitle" style="margin-top:14px">' + esc(l.title) + '</h2>' +
      '<p class="detail-meta">Shared by ' + esc(l.author || 'Teacher') + ' · ' + esc(formatDate(l.created)) + '</p>' +
      '<div class="detail-tags">' +
        (l.topic ? '<span class="tag">Topic: ' + esc(l.topic) + '</span>' : '') +
        cross +
      '</div>' +
      '<div class="detail-desc">' + esc(l.description || 'No description provided.') + '</div>' +
      (url ? '<div class="detail-box"><div><strong>Lesson plan file</strong><small>' + esc(url.split('/').pop()) + '</small></div>' +
        '<a class="btn btn-primary btn-sm" href="' + esc(url) + '" target="_blank" rel="noopener">Open / Download</a></div>' : '') +
      '<div class="detail-actions">' +
        (state.user ? '<button class="btn btn-ghost btn-sm" id="detailFavBtn">' + (isFav ? '★ Remove from saved' : '☆ Save plan') + '</button>' : '') +
        (l.url ? '<a class="btn btn-ghost btn-sm" href="' + esc(safeUrl(l.url)) + '" target="_blank" rel="noopener">View on YClas</a>' : '') +
        (isOwner ? '<button class="btn btn-danger btn-sm" id="detailDeleteBtn">Delete plan</button>' : '') +
      '</div>';

    const favBtn = $('#detailFavBtn');
    if (favBtn) favBtn.addEventListener('click', async () => {
      try {
        if (isFav) await api('/api/favorites/' + encodeURIComponent(l.id), { method: 'DELETE' });
        else await api('/api/favorites/' + encodeURIComponent(l.id), { method: 'POST' });
        await loadFavorites();
        closeModal('detailModal');
        await loadLessons();
        toast(isFav ? 'Removed from saved plans.' : 'Saved to your plans.');
      } catch (err) { toast(err.message); }
    });

    const delBtn = $('#detailDeleteBtn');
    if (delBtn) delBtn.addEventListener('click', async () => {
      if (!confirm('Delete "' + l.title + '"?')) return;
      try {
        await api('/api/listings/' + encodeURIComponent(l.id), { method: 'DELETE' });
        closeModal('detailModal');
        await loadLessons();
        toast('Lesson plan removed.');
      } catch (err) { toast(err.message); }
    });

    openModal('detailModal');
  }

  // ------------------------------------------------------------ Upload form

  function openUpload() {
    if (!state.user) {
      toast('Sign in first to upload a lesson plan.');
      openAuth();
      return;
    }
    $('#uploadError').hidden = true;
    $('#uploadForm').reset();
    $('#dropzoneText').textContent = 'Choose a file or drag it here';
    openModal('uploadModal');
  }

  async function submitUpload(e) {
    e.preventDefault();
    const err = $('#uploadError');
    err.hidden = true;
    const form = $('#uploadForm');
    const checked = [...form.querySelectorAll('input[name="crossCurriculum"]:checked')].map((c) => c.value);
    if (!checked.length) {
      err.textContent = 'Pick at least one cross-curriculum connection.';
      err.hidden = false;
      return;
    }
    const btn = $('#uploadSubmitBtn');
    btn.disabled = true;
    btn.textContent = 'Publishing…';
    try {
      await api('/api/listings', { method: 'POST', body: new FormData(form) });
      closeModal('uploadModal');
      state.view = 'browse';
      document.querySelectorAll('.nav-link').forEach((b) =>
        b.classList.toggle('active', b.dataset.view === 'browse'));
      document.querySelector('.filters').hidden = false;
      await loadLessons();
      toast('Lesson plan published!');
    } catch (exc) {
      err.textContent = exc.message;
      err.hidden = false;
    } finally {
      btn.disabled = false;
      btn.textContent = 'Publish lesson plan';
    }
  }

  // ----------------------------------------------------------------- Auth

  function openAuth() {
    $('#authError').hidden = true;
    $('#demoHint').hidden = state.config.mode !== 'demo';
    setAuthTab(state.authTab);
    openModal('authModal');
  }

  function setAuthTab(tab) {
    state.authTab = tab;
    document.querySelectorAll('[data-auth-tab]').forEach((b) =>
      b.classList.toggle('active', b.dataset.authTab === tab));
    $('#nameField').hidden = tab !== 'register';
    $('#authForm input[name="name"]').required = tab === 'register';
    $('#authSubmitBtn').textContent = tab === 'register' ? 'Create account' : 'Sign in';
    $('#authHeading').textContent = tab === 'register' ? 'Create account' : 'Sign in';
    $('#authError').hidden = true;
  }

  function updateUserUI() {
    const btn = $('#authBtn');
    const chip = document.querySelector('.user-chip');
    if (chip) chip.remove();
    if (state.user) {
      btn.textContent = 'Sign out';
      btn.insertAdjacentHTML('beforebegin',
        '<span class="user-chip">' + esc(state.user.name) + '</span>');
    } else {
      btn.textContent = 'Sign in';
    }
  }

  async function submitAuth(e) {
    e.preventDefault();
    const err = $('#authError');
    err.hidden = true;
    const form = $('#authForm');
    const data = Object.fromEntries(new FormData(form));
    try {
      const path = state.authTab === 'register' ? '/api/auth/register' : '/api/auth/login';
      const result = await api(path, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data),
      });
      state.user = result.user;
      updateUserUI();
      closeModal('authModal');
      form.reset();
      await loadFavorites();
      await loadLessons();
      toast('Welcome, ' + state.user.name + '!');
    } catch (exc) {
      err.textContent = exc.message;
      err.hidden = false;
    }
  }

  function setView(view) {
    state.view = view;
    document.querySelectorAll('.nav-link').forEach((b) =>
      b.classList.toggle('active', b.dataset.view === view));
    document.querySelector('.filters').hidden = view !== 'browse';
    loadLessons();
  }

  // --------------------------------------------------------------- Wiring

  async function init() {
    try {
      state.config = await api('/api/config');
      state.user = (await api('/api/me')).user;
    } catch (err) {
      toast('Could not reach the server: ' + err.message);
      return;
    }

    if (state.config.mode === 'demo') {
      $('#demoBanner').hidden = false;
      $('#demoHint').hidden = false;
      $('#footerMode').textContent = 'Local demo mode';
    } else {
      $('#footerMode').textContent = 'Connected to YClas';
    }

    setupFilters();
    const warnings = state.config.filters.warnings || [];
    if (warnings.length) {
      $('#setupNoticeText').innerHTML = '<strong>YClas setup check:</strong><ul>' +
        warnings.map((w) => '<li>' + esc(w) + '</li>').join('') + '</ul>';
      $('#setupNotice').hidden = false;
    }
    updateUserUI();
    await loadFavorites();
    await loadLessons();

    let searchTimer;
    const debouncedBrowse = () => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => setView('browse'), 220);
    };
    $('#searchInput').addEventListener('input', debouncedBrowse);
    ['#filterGrade', '#filterSubject', '#filterTopic', '#filterCross'].forEach((sel) =>
      $(sel).addEventListener('input', debouncedBrowse));
    $('#clearFiltersBtn').addEventListener('click', () => {
      $('#searchInput').value = '';
      ['#filterGrade', '#filterSubject', '#filterTopic', '#filterCross'].forEach((s) => { $(s).value = ''; });
      loadLessons();
    });

    document.querySelectorAll('.nav-link').forEach((b) =>
      b.addEventListener('click', () => setView(b.dataset.view)));
    $('#brandLink').addEventListener('click', (e) => { e.preventDefault(); setView('browse'); });
    $('#openUploadBtn').addEventListener('click', openUpload);
    $('#emptyUploadBtn').addEventListener('click', openUpload);
    $('#demoHelpBtn').addEventListener('click', () => openModal('helpModal'));

    $('#lessonGrid').addEventListener('click', (e) => {
      const card = e.target.closest('.lesson-card');
      if (card) showDetail(card.dataset.id);
    });
    $('#lessonGrid').addEventListener('keydown', (e) => {
      if (e.key !== 'Enter' && e.key !== ' ') return;
      const card = e.target.closest('.lesson-card');
      if (card) { e.preventDefault(); showDetail(card.dataset.id); }
    });

    document.querySelectorAll('[data-close]').forEach((b) =>
      b.addEventListener('click', () => closeModal(b.dataset.close)));
    document.querySelectorAll('.modal-backdrop').forEach((bd) =>
      bd.addEventListener('click', (e) => { if (e.target === bd) closeModal(bd.id); }));
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') document.querySelectorAll('.modal-backdrop').forEach((m) => closeModal(m.id));
    });

    $('#uploadForm').addEventListener('submit', submitUpload);
    $('#authForm').addEventListener('submit', submitAuth);
    document.querySelectorAll('[data-auth-tab]').forEach((b) =>
      b.addEventListener('click', () => setAuthTab(b.dataset.authTab)));

    $('#authBtn').addEventListener('click', async () => {
      if (!state.user) return openAuth();
      await api('/api/auth/logout', { method: 'POST' });
      state.user = null;
      updateUserUI();
      await loadFavorites();
      await loadLessons();
      toast('Signed out.');
    });

    const fileInput = $('#fileInput');
    const dropzone = $('#dropzone');
    fileInput.addEventListener('change', () => {
      $('#dropzoneText').textContent = fileInput.files[0]
        ? '📎 ' + fileInput.files[0].name : 'Choose a file or drag it here';
    });
    ['dragover', 'dragenter'].forEach((evt) => dropzone.addEventListener(evt, (e) => {
      e.preventDefault(); dropzone.classList.add('dragover');
    }));
    ['dragleave', 'drop'].forEach((evt) => dropzone.addEventListener(evt, (e) => {
      e.preventDefault(); dropzone.classList.remove('dragover');
    }));
    dropzone.addEventListener('drop', (e) => {
      if (e.dataTransfer.files.length) {
        fileInput.files = e.dataTransfer.files;
        fileInput.dispatchEvent(new Event('change'));
      }
    });
  }

  document.addEventListener('DOMContentLoaded', init);
})();
