import { getActiveCandidate } from '../state.js';
import { escapeHTML, getResumeUrl } from '../utils.js';

export function renderProfileView() {
  const candidate = getActiveCandidate();

  // Sync sidebar candidate widget
  const sideName = document.getElementById('sidebar-candidate-name');
  const sideRole = document.getElementById('sidebar-candidate-role');
  const resetSideBtn = document.getElementById('reset-profile-nav-btn');
  const resetPageBtn = document.getElementById('profile-reset-btn');

  if (sideName) {
    sideName.textContent = candidate.isCustom ? `${candidate.name} (Custom)` : candidate.name;
  }
  if (sideRole) sideRole.textContent = candidate.title;
  if (resetSideBtn) resetSideBtn.style.display = candidate.isCustom ? 'inline-flex' : 'none';
  if (resetPageBtn) resetPageBtn.style.display = candidate.isCustom ? 'inline-flex' : 'none';

  const dlBtn = document.getElementById('profile-download-master-btn');
  if (dlBtn) dlBtn.href = getResumeUrl('Aksam_Akbar_Resume.pdf', true);

  const summaryCard = document.getElementById('profile-summary-card');
  if (!summaryCard) return;

  summaryCard.innerHTML = `
    <div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; margin-bottom: 14px;">
      <div>
        <h2 class="surface-title">${escapeHTML(candidate.name)}</h2>
        <p class="surface-sub" style="margin-bottom: 0;">${escapeHTML(candidate.title)}</p>
      </div>
      <span class="badge ${candidate.isCustom ? 'badge-custom-profile' : 'kw-matched'}">
        ${candidate.isCustom ? 'Custom Uploaded CV' : 'Default Master Profile'}
      </span>
    </div>

    <div class="info-list">
      <div class="info-tile">
        <div class="info-tile-label">Email</div>
        <div class="info-tile-val">${escapeHTML(candidate.email)}</div>
      </div>
      <div class="info-tile">
        <div class="info-tile-label">Phone</div>
        <div class="info-tile-val">${escapeHTML(candidate.phone)}</div>
      </div>
      <div class="info-tile">
        <div class="info-tile-label">Notice Period</div>
        <div class="info-tile-val">${escapeHTML(candidate.noticePeriod)}</div>
      </div>
      <div class="info-tile">
        <div class="info-tile-label">Expected CTC</div>
        <div class="info-tile-val">${escapeHTML(candidate.expectedCtc)}</div>
      </div>
    </div>

    <div style="font-size: 12px; font-weight: 700; color: var(--text-secondary); margin-bottom: 8px;">
      Active Matching Skills (${candidate.skills.length})
    </div>
    <div class="keywords-row" style="margin-top: 0;">
      ${candidate.skills.map(skill => `<span class="kw-chip kw-matched">✓ ${escapeHTML(skill)}</span>`).join('')}
    </div>
  `;
}
