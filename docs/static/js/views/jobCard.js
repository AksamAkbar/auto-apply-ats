import { appState } from '../state.js';
import {
  escapeHTML,
  getJobMatched,
  getJobMissing,
  getJobScore,
  getResumeUrl,
  isUaeOrDubaiLocation
} from '../utils.js';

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

export function createJobCardHTML(job, { trackerMode = false, showUaeSkillLink = false } = {}) {
  const score = getJobScore(job);
  const matched = getJobMatched(job);
  const missing = getJobMissing(job);
  const isCustom = Boolean(appState.activeProfile);
  const isHot = job.is_hot === 1 || (job.days_ago !== undefined && job.days_ago <= 1);
  const isTracked = ['applied', 'interview', 'offer', 'rejected'].includes(job.status);
  const isUae = showUaeSkillLink || isUaeOrDubaiLocation(job.location);

  const hotBadge = isHot ? '<span class="badge badge-hot">🔥 &lt;24h Hot</span>' : '';
  const prioBadge = getLocationPriorityBadge(job);
  const customBadge = isCustom
    ? `<span class="badge badge-custom-profile">👤 ${escapeHTML(appState.activeProfile.name.split(' ')[0])}</span>`
    : '';
  const scoreLabel = isCustom ? 'CV Match' : 'ATS Match';

  const resumeHref = getResumeUrl(job.tailored_pdf_path, true);

  const missingChipsHTML = missing.slice(0, 3).map(k => {
    if (isUae) {
      return `<button type="button" class="kw-chip kw-missing kw-chip-link" data-action="open-uae-skill-gap" data-skill-name="${escapeHTML(k)}" title="View UAE/Dubai skill gap roadmap for ${escapeHTML(k)}">+ ${escapeHTML(k)} (UAE/Dubai Gap ↗)</button>`;
    }
    return `<span class="kw-chip kw-missing">+ ${escapeHTML(k)}</span>`;
  }).join('');

  const uaeSkillLinkRow = isUae
    ? `<div style="margin-top: 8px; display: flex; align-items: center; justify-content: space-between; gap: 8px;">
         <button type="button" class="btn btn-ghost btn-sm" style="padding: 3px 6px; font-size: 11px; color: var(--warning-dark);" data-action="open-uae-skill-gap" data-skill-name="${escapeHTML(missing[0] || '')}">
           💡 Linked UAE &amp; Dubai Skill Gaps &rarr;
         </button>
       </div>`
    : '';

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
          ${missingChipsHTML}
        </div>
        ${uaeSkillLinkRow}
      </div>

      <div class="job-card-actions">
        ${actionsHTML}
      </div>
    </article>
  `;
}
