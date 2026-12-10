import {
  fetchJobsList,
  fetchSkillGapsList,
  fetchSystemStatus,
  persistJobStatus,
  persistSkillCompletion,
  runLiveJobScan,
  sendDailyDigestApi
} from './api.js';
import {
  closeReviewModal,
  confirmModalSubmission,
  copyQuickField,
  handlePortalLaunch,
  openReviewModal,
  solveCopilotQuestion,
  solveQuestionInChatGPT,
  switchCopilotTab
} from './copilot.js';
import {
  clearActiveProfile,
  extractTextFromPDF,
  parseResumeText,
  reScoreJobsForProfile,
  saveActiveProfile
} from './resumeParser.js';
import { appState, loadSavedProfile } from './state.js?v=4.1';
import { copyToClipboard, escapeHTML, isStaticHost, showToast, skillCardDomId } from './utils.js?v=4.1';
import { renderDashboardJobs, renderDashboardKPIs } from './views/dashboardView.js?v=4.1';
import { renderProfileView } from './views/profileView.js?v=4.1';
import { renderSkillGapsView } from './views/skillGapsView.js?v=4.1';
import { renderTrackerView } from './views/trackerView.js?v=4.1';
import { renderUaeDubaiView } from './views/uaeDubaiView.js?v=4.1';

const VIEW_META = {
  review: {
    title: 'India Jobs (0–2 YOE)',
    subtitle: 'Live LinkedIn & Indeed openings across India tailored to 90%+ ATS alignment'
  },
  'uae-dubai': {
    title: 'Dubai Jobs (UAE Hub)',
    subtitle: 'Live Dubai & UAE openings with >80% ATS match, linked to UAE & Dubai skill gaps'
  },
  tracker: {
    title: 'Application Tracker',
    subtitle: 'Manage active applications, interviews, offers, and tailored CV archives'
  },
  'skill-gaps': {
    title: 'Skill Gaps & Learning Roadmap',
    subtitle: 'Track in-demand skills across India, UAE, Dubai & GCC hiring markets'
  },
  profile: {
    title: 'Candidate Profile & Resume',
    subtitle: 'Inspect active matching profile or score openings against another CV'
  }
};

function updateEnvironmentUI() {
  const staticMode = isStaticHost();
  const modeLabel = document.getElementById('runtime-mode-label');
  if (modeLabel) modeLabel.textContent = staticMode ? 'Static GitHub Hub' : 'Live Local Server';

  const previewBtn = document.getElementById('preview-digest-btn');
  if (previewBtn) {
    previewBtn.href = staticMode ? './daily_digest.html' : '/api/digests/preview';
  }

  const cycleDateEl = document.getElementById('cycle-date-text');
  if (cycleDateEl) {
    cycleDateEl.textContent = new Date().toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric'
    });
  }
}

function renderActiveView() {
  renderDashboardKPIs();
  renderProfileView();
  renderUaeDubaiView();

  if (appState.activeView === 'review') {
    renderDashboardJobs();
  } else if (appState.activeView === 'tracker') {
    renderTrackerView();
  } else if (appState.activeView === 'skill-gaps') {
    renderSkillGapsView();
  }
}

export function switchView(viewName) {
  if (!VIEW_META[viewName]) return;
  appState.activeView = viewName;

  document.querySelectorAll('.nav-item[data-view]').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.view === viewName);
  });

  document.querySelectorAll('.view-panel').forEach(panel => {
    panel.classList.toggle('active', panel.id === `view-${viewName}`);
  });

  const titleEl = document.getElementById('page-title');
  const subEl = document.getElementById('page-subtitle');
  if (titleEl) titleEl.textContent = VIEW_META[viewName].title;
  if (subEl) subEl.textContent = VIEW_META[viewName].subtitle;

  closeMobileSidebar();
  renderActiveView();
}

function openMobileSidebar() {
  document.getElementById('app-sidebar')?.classList.add('open');
  document.getElementById('sidebar-backdrop')?.classList.add('open');
}

function closeMobileSidebar() {
  document.getElementById('app-sidebar')?.classList.remove('open');
  document.getElementById('sidebar-backdrop')?.classList.remove('open');
}

async function refreshAllData() {
  await Promise.all([
    fetchSystemStatus().catch(err => console.error('Status load error:', err)),
    fetchJobsList().catch(err => console.error('Jobs load error:', err)),
    fetchSkillGapsList().catch(err => console.error('Skill gaps load error:', err))
  ]);

  if (appState.activeProfile) {
    reScoreJobsForProfile(appState.activeProfile);
  }
  renderSkillGapsView();
  renderActiveView();
}

async function handleJobScan() {
  if (isStaticHost()) {
    showToast('ℹ️ Live scanning runs locally via <code>python ats/run.py</code>. Static hub auto-rotates daily.');
    return;
  }
  const btn = document.getElementById('scan-jobs-btn');
  const original = btn.innerHTML;
  btn.innerHTML = '<span class="spinner"></span> Scanning...';
  btn.disabled = true;

  try {
    const data = await runLiveJobScan();
    showToast(`✅ ${escapeHTML(data.message || 'Scan completed.')}`);
    await refreshAllData();
  } catch (err) {
    showToast(`⚠️ Scan failed: ${escapeHTML(err.message)}`);
  } finally {
    btn.innerHTML = original;
    btn.disabled = false;
  }
}

async function handleSendDigest() {
  if (isStaticHost()) {
    window.open('./daily_digest.html', '_blank', 'noopener,noreferrer');
    showToast('📄 Opened daily digest preview in a new tab.');
    return;
  }

  const btn = document.getElementById('send-digest-btn');
  btn.disabled = true;
  try {
    const data = await sendDailyDigestApi();
    if (data.success) {
      if (!data.smtp_configured) {
        window.open('/api/digests/preview', '_blank', 'noopener,noreferrer');
      }
      showToast(`✅ ${escapeHTML(data.message || 'Daily digest generated.')}`);
    } else {
      showToast(`⚠️ ${escapeHTML(data.message || 'Could not send digest.')}`);
    }
  } catch (err) {
    showToast(`⚠️ Error sending digest: ${escapeHTML(err.message)}`);
  } finally {
    btn.disabled = false;
  }
}

// --- Resume Upload Modal Handlers ---
function openResumeUploadModal() {
  const modal = document.getElementById('resume-upload-modal');
  if (!modal) return;
  modal.classList.add('open');

  ['upload-parsing-status', 'parsed-profile-preview', 'apply-parsed-profile-btn', 'paste-resume-area'].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.style.display = 'none';
  });
  appState.parsedStagingProfile = null;
}

function closeResumeUploadModal() {
  document.getElementById('resume-upload-modal')?.classList.remove('open');
}

function renderParsedProfilePreview(profile) {
  const setText = (id, text) => {
    const el = document.getElementById(id);
    if (el) el.textContent = text;
  };
  setText('preview-candidate-name', profile.name);
  setText('preview-candidate-headline', profile.title);
  setText('preview-candidate-email', profile.email || 'N/A');
  setText('preview-candidate-phone', profile.phone || 'N/A');
  setText('preview-skills-count', profile.skills.length);

  const tags = document.getElementById('preview-skills-tags');
  if (tags) {
    tags.innerHTML = profile.skills.map(s => `<span class="kw-chip kw-matched">✓ ${escapeHTML(s)}</span>`).join('');
  }

  const preview = document.getElementById('parsed-profile-preview');
  const applyBtn = document.getElementById('apply-parsed-profile-btn');
  if (preview) preview.style.display = 'block';
  if (applyBtn) applyBtn.style.display = 'inline-flex';
}

async function processResumeFile(file) {
  const statusDiv = document.getElementById('upload-parsing-status');
  const statusText = document.getElementById('parsing-status-text');
  if (statusDiv) statusDiv.style.display = 'block';
  if (statusText) statusText.textContent = `Reading ${file.name}...`;

  try {
    const lower = file.name.toLowerCase();
    let rawText = '';

    if (lower.endsWith('.pdf')) {
      if (statusText) statusText.textContent = 'Parsing PDF in browser...';
      rawText = await extractTextFromPDF(file);
    } else if (lower.endsWith('.json')) {
      const jsonText = await file.text();
      try {
        const jsonData = JSON.parse(jsonText);
        appState.parsedStagingProfile = {
          name: jsonData.name || file.name.replace(/\.[^/.]+$/, '').toUpperCase(),
          email: jsonData.contact?.email || jsonData.email || '',
          phone: jsonData.contact?.phone || jsonData.phone || '',
          title: jsonData.title || 'Data & Business Analyst',
          skills: jsonData.skills || ['SQL', 'Excel', 'Power BI'],
          raw_text: jsonText.slice(0, 1000)
        };
        renderParsedProfilePreview(appState.parsedStagingProfile);
        return;
      } catch {
        rawText = jsonText;
      }
    } else {
      rawText = await file.text();
    }

    if (!rawText || rawText.trim().length < 30) {
      throw new Error('Could not extract readable text. Try pasting resume text directly.');
    }

    appState.parsedStagingProfile = parseResumeText(rawText, file.name);
    renderParsedProfilePreview(appState.parsedStagingProfile);
  } catch (err) {
    showToast(`⚠️ ${escapeHTML(err.message)}`);
    const pasteArea = document.getElementById('paste-resume-area');
    if (pasteArea) pasteArea.style.display = 'block';
  } finally {
    if (statusDiv) statusDiv.style.display = 'none';
  }
}

function bindEvents() {
  // Sidebar navigation & mobile drawer
  document.querySelectorAll('.nav-item[data-view]').forEach(btn => {
    btn.addEventListener('click', () => switchView(btn.dataset.view));
  });
  document.getElementById('mobile-menu-btn')?.addEventListener('click', openMobileSidebar);
  document.getElementById('sidebar-close-btn')?.addEventListener('click', closeMobileSidebar);
  document.getElementById('sidebar-backdrop')?.addEventListener('click', closeMobileSidebar);

  // Topbar actions
  document.getElementById('scan-jobs-btn')?.addEventListener('click', handleJobScan);
  document.getElementById('send-digest-btn')?.addEventListener('click', handleSendDigest);
  document.getElementById('global-search-input')?.addEventListener('input', e => {
    appState.filters.search = e.target.value.trim();
    renderActiveView();
  });

  // Apply Hub filters
  document.getElementById('role-filter')?.addEventListener('change', e => {
    appState.filters.role = e.target.value.toLowerCase();
    renderDashboardJobs();
  });
  document.getElementById('location-filter')?.addEventListener('change', e => {
    appState.filters.location = e.target.value.toLowerCase();
    renderDashboardJobs();
  });
  document.getElementById('freshness-filter')?.addEventListener('change', e => {
    appState.filters.freshness = e.target.value;
    renderDashboardJobs();
  });
  document.getElementById('sort-filter')?.addEventListener('change', e => {
    appState.filters.sort = e.target.value;
    renderDashboardJobs();
  });
  document.getElementById('clear-filters-btn')?.addEventListener('click', () => {
    appState.filters = { role: 'all', location: 'all', freshness: 'all', sort: 'priority', search: '' };
    document.getElementById('role-filter').value = 'all';
    document.getElementById('location-filter').value = 'all';
    document.getElementById('freshness-filter').value = 'all';
    document.getElementById('sort-filter').value = 'priority';
    document.getElementById('global-search-input').value = '';
    renderDashboardJobs();
  });

  // Tracker stage pills
  document.getElementById('tracker-stage-pills')?.addEventListener('click', e => {
    const btn = e.target.closest('.pill-filter');
    if (!btn) return;
    appState.trackerStage = btn.dataset.stage || 'all';
    renderTrackerView();
  });

  // Skill filter pills
  document.getElementById('skill-filter-pills')?.addEventListener('click', e => {
    const btn = e.target.closest('.pill-filter');
    if (!btn) return;
    appState.skillFilter = btn.dataset.skillFilter || 'all';
    appState.highlightedSkill = null;
    renderSkillGapsView();
  });

  // UAE & Dubai Hub filters & skill gap shortcut
  document.getElementById('uae-role-filter')?.addEventListener('change', e => {
    appState.uaeFilters.role = e.target.value.toLowerCase();
    renderUaeDubaiView();
  });
  document.getElementById('uae-freshness-filter')?.addEventListener('change', e => {
    appState.uaeFilters.freshness = e.target.value;
    renderUaeDubaiView();
  });
  document.getElementById('uae-sort-filter')?.addEventListener('change', e => {
    appState.uaeFilters.sort = e.target.value;
    renderUaeDubaiView();
  });
  document.getElementById('uae-clear-filters-btn')?.addEventListener('click', () => {
    appState.uaeFilters = { role: 'all', freshness: 'all', sort: 'newest' };
    appState.filters.search = '';
    document.getElementById('uae-role-filter').value = 'all';
    document.getElementById('uae-freshness-filter').value = 'all';
    document.getElementById('uae-sort-filter').value = 'newest';
    document.getElementById('global-search-input').value = '';
    renderUaeDubaiView();
  });
  document.getElementById('uae-open-skill-gaps-btn')?.addEventListener('click', () => {
    appState.skillFilter = 'uae';
    appState.highlightedSkill = null;
    switchView('skill-gaps');
  });

  // Profile upload & reset triggers
  ['upload-resume-nav-btn', 'sidebar-upload-btn', 'profile-open-upload-btn'].forEach(id => {
    document.getElementById(id)?.addEventListener('click', openResumeUploadModal);
  });
  ['reset-profile-nav-btn', 'profile-reset-btn'].forEach(id => {
    document.getElementById(id)?.addEventListener('click', () => {
      clearActiveProfile();
      renderActiveView();
      showToast('↺ Restored default profile (Aksam Akbar).');
    });
  });

  // Upload modal interactions
  ['close-upload-modal-btn', 'cancel-upload-modal-btn'].forEach(id => {
    document.getElementById(id)?.addEventListener('click', closeResumeUploadModal);
  });
  const dropzone = document.getElementById('resume-dropzone');
  const fileInput = document.getElementById('resume-file-input');
  dropzone?.addEventListener('click', () => fileInput?.click());
  fileInput?.addEventListener('change', e => {
    const file = e.target.files?.[0];
    if (file) processResumeFile(file);
  });
  if (dropzone) {
    ['dragenter', 'dragover'].forEach(evt =>
      dropzone.addEventListener(evt, e => {
        e.preventDefault();
        dropzone.classList.add('dragover');
      })
    );
    ['dragleave', 'drop'].forEach(evt =>
      dropzone.addEventListener(evt, e => {
        e.preventDefault();
        dropzone.classList.remove('dragover');
      })
    );
    dropzone.addEventListener('drop', e => {
      const file = e.dataTransfer?.files?.[0];
      if (file) processResumeFile(file);
    });
  }
  document.getElementById('toggle-paste-btn')?.addEventListener('click', () => {
    const area = document.getElementById('paste-resume-area');
    if (!area) return;
    const isHidden = area.style.display === 'none';
    area.style.display = isHidden ? 'block' : 'none';
  });
  document.getElementById('parse-pasted-btn')?.addEventListener('click', () => {
    const text = document.getElementById('paste-resume-text')?.value?.trim();
    if (!text || text.length < 30) {
      showToast('⚠️ Paste at least a few lines of resume text first.');
      return;
    }
    appState.parsedStagingProfile = parseResumeText(text, 'Pasted_Resume');
    renderParsedProfilePreview(appState.parsedStagingProfile);
  });
  document.getElementById('apply-parsed-profile-btn')?.addEventListener('click', () => {
    if (!appState.parsedStagingProfile) return;
    saveActiveProfile(appState.parsedStagingProfile);
    closeResumeUploadModal();
    renderActiveView();
    showToast(`✨ Profile applied for ${escapeHTML(appState.parsedStagingProfile.name)}!`);
  });

  // Review modal interactions
  ['close-review-modal-btn', 'footer-close-modal-btn'].forEach(id => {
    document.getElementById(id)?.addEventListener('click', closeReviewModal);
  });
  document.querySelectorAll('.copilot-tab-btn').forEach(btn => {
    btn.addEventListener('click', () => switchCopilotTab(btn.dataset.copilotTab));
  });
  document.getElementById('copy-resume-path-btn')?.addEventListener('click', () => {
    copyToClipboard(document.getElementById('copilot-resume-path')?.value, 'Resume Path');
  });
  document.getElementById('copilot-quick-copy-grid')?.addEventListener('click', e => {
    const btn = e.target.closest('[data-copy-field]');
    if (btn) copyQuickField(btn.dataset.copyField);
  });
  document.querySelectorAll('[data-copy-literal]').forEach(btn => {
    btn.addEventListener('click', () => {
      copyToClipboard(btn.dataset.copyLiteral, btn.dataset.copyLabel || 'Answer');
    });
  });
  document.getElementById('copy-resp-pricing-btn')?.addEventListener('click', () => {
    copyToClipboard(document.getElementById('tailored-resp-pricing')?.value, 'Junior Pricing Analyst Summary');
  });
  document.getElementById('copy-resp-pm-btn')?.addEventListener('click', () => {
    copyToClipboard(document.getElementById('tailored-resp-pm')?.value, 'Associate Project Manager Summary');
  });
  document.getElementById('copy-cover-letter-btn')?.addEventListener('click', () => {
    copyToClipboard(document.getElementById('modal-cover-letter')?.value, 'Cover Letter');
  });
  document.getElementById('ask-copilot-btn')?.addEventListener('click', solveCopilotQuestion);
  document.getElementById('solve-chatgpt-btn')?.addEventListener('click', solveQuestionInChatGPT);
  document.getElementById('copilot-copy-answer-btn')?.addEventListener('click', () => {
    copyToClipboard(document.getElementById('copilot-answer-output')?.value, 'Generated Answer');
  });
  document.querySelectorAll('[data-prompt-preset]').forEach(chip => {
    chip.addEventListener('click', () => {
      const qInput = document.getElementById('copilot-custom-question');
      if (qInput) {
        qInput.value = chip.dataset.promptPreset;
        solveCopilotQuestion();
      }
    });
  });
  document.getElementById('modal-launch-portal-btn')?.addEventListener('click', handlePortalLaunch);
  document.getElementById('modal-confirm-btn')?.addEventListener('click', () => confirmModalSubmission(refreshAllData));

  // Backdrop click & Escape key to close modals
  document.getElementById('review-modal')?.addEventListener('click', e => {
    if (e.target.id === 'review-modal') closeReviewModal();
  });
  document.getElementById('resume-upload-modal')?.addEventListener('click', e => {
    if (e.target.id === 'resume-upload-modal') closeResumeUploadModal();
  });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
      closeReviewModal();
      closeResumeUploadModal();
      closeMobileSidebar();
    }
  });

  // Delegated dynamic workspace actions
  document.addEventListener('click', e => {
    const target = e.target.closest('[data-action]');
    if (!target) return;
    const action = target.dataset.action;
    const jobId = target.dataset.jobId;

    if (action === 'review-job' && jobId) {
      openReviewModal(jobId);
    } else if (action === 'apply-job' && jobId) {
      const job = appState.jobs.find(j => j.id === jobId);
      if (job?.url && job.url.startsWith('http')) {
        window.open(job.url, '_blank', 'noopener,noreferrer');
      }
      openReviewModal(jobId);
    } else if (action === 'scan-jobs') {
      handleJobScan();
    } else if (action === 'switch-view' && target.dataset.view) {
      appState.highlightedSkill = null;
      switchView(target.dataset.view);
    } else if (action === 'open-uae-skill-gap') {
      const skillName = target.dataset.skillName || '';
      appState.skillFilter = 'uae';
      appState.highlightedSkill = skillName || null;
      switchView('skill-gaps');
      if (skillName) {
        requestAnimationFrame(() => {
          const card = document.getElementById(skillCardDomId(skillName));
          card?.scrollIntoView({ behavior: 'smooth', block: 'center' });
        });
      }
    }
  });

  document.addEventListener('change', async e => {
    const target = e.target.closest('[data-action]');
    if (!target) return;
    const action = target.dataset.action;

    if (action === 'change-job-status') {
      const jobId = target.dataset.jobId;
      await persistJobStatus(jobId, target.value);
      showToast(`✅ Updated status to ${escapeHTML(target.value)}.`);
      await refreshAllData();
    } else if (action === 'toggle-skill') {
      const skillName = target.dataset.skillName;
      await persistSkillCompletion(skillName, target.checked);
      renderSkillGapsView();
      showToast(target.checked ? `✅ Marked ${escapeHTML(skillName)} as mastered!` : `↩️ Unmarked ${escapeHTML(skillName)}.`);
    }
  });
}

async function initApp() {
  loadSavedProfile();
  updateEnvironmentUI();
  bindEvents();
  await refreshAllData();
}

document.addEventListener('DOMContentLoaded', initApp);
