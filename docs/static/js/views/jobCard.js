import { appState } from '../state.js';
import { escapeHTML, getJobMatched, getJobMissing, getJobScore, getResumeUrl } from '../utils.js';

function getLocationPriorityBadge(job) {
  const loc = (job.location || '').toLowerCase();
  if (loc.includes('dubai') || loc.includes('uae') || loc.includes('united arab emirates')) {
    return '<span class="badge badge-gcc">🌍 GCC: Dubai (UAE)</span>';
  }
  if (loc.includes('saudi') || loc.includes('riyadh') || loc.includes('jeddah')) {
    return '<span class="badge badge-gcc">🌍 GCC: Saudi Arabia</span>';
  }
  if (loc.includes('qatar') || loc.includes('doha')) {
    return '<span class="badge badge-gcc">🌍 GCC: Qatar</span>';
  }
  if (loc.includes('kuwait') || loc.includes('bahrain') || loc.includes('oman') || job.location_priority === 4) {
    return `<span class="badge badge-gcc">🌍 GCC: ${escapeHTML(job.location)}</span>`;
  }
  if (job.location_priority === 1) return '<span class="badge badge-priority">📍 Priority 1: Bengaluru</span>';
  if (job.location_priority === 2) return '<span class="badge badge-priority">📍 Priority 2: Kerala</span>';
  if (job.location_priority === 3) return '<span class="badge badge-priority">📍 Priority 3: Metro Hub</span>';
  return '';
}

export function createJobCardHTML(job, { trackerMode = false } = {}) {
  const score = getJobScore(job);
  const matched = getJobMatched(job);
  const missing = getJobMissing(job);
  const isCustom = Boolean(appState.activeProfile);
  const isHot = job.is_hot === 1 || (job.days_ago !== undefined && job.days_ago <= 1);
  const isTracked = ['applied', 'interview', 'offer', 'rejected'].includes(job.status);

  const hotBadge = isHot ? '<span class="badge badge-hot">🔥 &lt;24h Hot</span>' : '';
  const prioBadge = getLocationPriorityBadge(job);
  const customBadge = isCustom
    ? `<span class="badge badge-custom-profile">👤 ${escapeHTML(appState.activeProfile.name.split(' ')[0])}</span>`
    : '';
  const scoreLabel = isCustom ? 'CV Match' : 'ATS Match';

  const resumeHref = getResumeUrl(job.tailored_pdf_path, true);

  const actionsHTML = isTracked || trackerMode
    ? `
      <button type="button" class="btn btn-outline btn-grow" data-action="review-job" data-job-id="${escapeHTML(job.id)}">
        👁️ Review Details
      </button>
      <select class="filter-select" data-action="change-job-status" data-job-id="${escapeHTML(job.id)}" aria-label="Application status">
        <option value="applied" ${job.status === 'applied' ? 'selected' : ''}>Applied</option>
        <option value="interview" ${job.status === 'interview' ? 'selected' : ''}>Interview 🎉</option>
        <option value="offer" ${job.status === 'offer' ? 'selected' : ''}>Offer 🏆</option>
        <option value="rejected" ${job.status === 'rejected' ? 'selected' : ''}>Archived</option>
      </select>
      <a href="${resumeHref}" target="_blank" rel="noopener noreferrer" class="btn btn-outline btn-sm">
        📄 CV
      </a>
    `
    : `
      <button type="button" class="btn btn-outline btn-grow" data-action="review-job" data-job-id="${escapeHTML(job.id)}">
        👁️ Review &amp; Copilot
      </button>
      <button type="button" class="btn btn-primary" data-action="apply-job" data-job-id="${escapeHTML(job.id)}">
        ⚡ Apply
      </button>
    `;

  return `
    <article class="job-card" id="card-${escapeHTML(job.id)}">
      <div>
        <div class="job-card-top">
          <div style="min-width: 0;">
            <div class="job-badges">
              ${hotBadge}
              ${prioBadge}
              ${customBadge}
            </div>
            <h3 class="job-title">${escapeHTML(job.title)}</h3>
            <div class="job-company">${escapeHTML(job.company)}</div>
          </div>
          <div class="ats-score-box ${isCustom ? 'is-custom' : ''}">
            <div class="ats-score-num">${score}%</div>
            <div class="ats-score-lbl">${scoreLabel}</div>
          </div>
        </div>

        <div class="job-meta">
          <span>📍 ${escapeHTML(job.location)}</span>
          <span>📅 ${escapeHTML(job.posted_date || 'Recent')}</span>
          <span>💼 ${escapeHTML(job.experience_req || '0-2 Yrs')}</span>
          <span>🔗 ${escapeHTML(job.source)}</span>
        </div>

        <p class="job-desc">${escapeHTML(job.description)}</p>

        <div class="keywords-row">
          ${matched.slice(0, 4).map(k => `<span class="kw-chip kw-matched">✓ ${escapeHTML(k)}</span>`).join('')}
          ${missing.slice(0, 2).map(k => `<span class="kw-chip kw-missing">+ ${escapeHTML(k)}</span>`).join('')}
        </div>
      </div>

      <div class="job-card-actions">
        ${actionsHTML}
      </div>
    </article>
  `;
}
