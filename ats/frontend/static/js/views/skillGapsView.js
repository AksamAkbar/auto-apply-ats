import { appState } from '../state.js';
import { escapeHTML, getJobMissing, skillCardDomId } from '../utils.js';
import { getEligibleUaeDubaiJobs, isUaeDubaiSkill } from './uaeDubaiView.js';

function getMatchingUaeJobsForSkill(skillName, uaeJobs) {
  const sLower = (skillName || '').toLowerCase();
  if (!sLower) return [];
  return uaeJobs.filter(job => {
    const missing = getJobMissing(job).map(k => k.toLowerCase());
    const desc = (job.description || '').toLowerCase();
    return missing.some(k => k.includes(sLower) || sLower.includes(k)) || desc.includes(sLower);
  });
}

export function renderSkillGapsView() {
  const container = document.getElementById('skill-gaps-grid');
  if (!container) return;

  const gaps = appState.skillGaps;
  const uaeJobs = getEligibleUaeDubaiJobs();
  const total = gaps.length;
  const completed = gaps.filter(s => s.is_completed).length;
  const pending = total - completed;
  const gcc = gaps.filter(s => s.is_gcc_priority || (s.gcc_countries && s.gcc_countries.length > 0)).length;
  const uaeCount = gaps.filter(s => isUaeDubaiSkill(s, uaeJobs)).length;

  const setText = (id, val) => {
    const el = document.getElementById(id);
    if (el) el.textContent = val;
  };

  setText('count-all-skills', total);
  setText('count-pending-skills', pending);
  setText('count-completed-skills', completed);
  setText('count-gcc-skills', gcc);
  setText('count-uae-skills', uaeCount);
  setText('nav-count-skills', pending);

  const pct = total > 0 ? Math.round((completed / total) * 100) : 0;
  setText('skill-progress-text', `${completed} of ${total} Mastered (${pct}%)`);
  const fill = document.getElementById('skill-progress-fill');
  if (fill) fill.style.width = `${pct}%`;

  const activeFilter = appState.skillFilter || 'all';
  document.querySelectorAll('#skill-filter-pills .pill-filter').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.skillFilter === activeFilter);
  });

  const query = (appState.filters.search || '').toLowerCase();
  const filtered = gaps.filter(s => {
    if (activeFilter === 'pending' && s.is_completed) return false;
    if (activeFilter === 'completed' && !s.is_completed) return false;
    if (activeFilter === 'gcc' && !s.is_gcc_priority && !(s.gcc_countries && s.gcc_countries.length > 0)) return false;
    if (activeFilter === 'uae' && !isUaeDubaiSkill(s, uaeJobs)) return false;
    if (query) {
      const hay = `${s.skill_name} ${s.category} ${s.why_it_matters || ''}`.toLowerCase();
      if (!hay.includes(query)) return false;
    }
    return true;
  });

  if (filtered.length === 0) {
    container.innerHTML = `
      <div class="empty-state">
        <h3>No skills in this filter</h3>
        <p>Try switching back to All Skills or clearing your search box.</p>
      </div>
    `;
    return;
  }

  container.innerHTML = filtered.map(gap => {
    const isDone = Boolean(gap.is_completed);
    const gccList = gap.gcc_countries || [];
    const hasUae = isUaeDubaiSkill(gap, uaeJobs);
    const matchingUaeJobs = hasUae ? getMatchingUaeJobsForSkill(gap.skill_name, uaeJobs) : [];
    const isHighlighted =
      appState.highlightedSkill &&
      appState.highlightedSkill.toLowerCase() === gap.skill_name.toLowerCase();

    const geminiPrompt = gap.gemini_prompt ||
      `Act as a senior data analytics coach. Teach me ${gap.skill_name} for a Junior to Mid Business & Data Analyst. Provide: 1) Core fundamentals with SQL/Excel/Power BI, 2) Top 5 interview use cases, 3) Practical templates, and 4) A weekend portfolio project.`;
    const ytQuery = gap.youtube_query || `${gap.skill_name} tutorial for data analyst full course`;
    const ytUrl = `https://www.youtube.com/results?search_query=${encodeURIComponent(ytQuery)}`;
    const chatGptUrl = `https://chatgpt.com/?q=${encodeURIComponent(geminiPrompt)}`;

    const uaeJobNames = matchingUaeJobs
      .slice(0, 3)
      .map(j => `${j.company} (${j.title})`)
      .join(', ');

    return `
      <article class="skill-card ${isDone ? 'is-mastered' : ''} ${isHighlighted ? 'is-highlighted' : ''}" id="${skillCardDomId(gap.skill_name)}">
        <div class="skill-check-banner">
          <label class="skill-checkbox-label">
            <input type="checkbox" class="skill-checkbox" data-action="toggle-skill" data-skill-name="${escapeHTML(gap.skill_name)}" ${isDone ? 'checked' : ''}>
            <span>${isDone ? '✅ Mastered & Ready' : '⬜ Mark as Mastered'}</span>
          </label>
          <span style="font-size: 11.5px; font-weight: 700; color: ${isDone ? 'var(--success-dark)' : 'var(--text-muted)'};">
            ${isDone ? 'Saved in Archive' : '⏱️ ' + escapeHTML(gap.estimated_hours || '10-15 Hours')}
          </span>
        </div>

        <div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 8px;">
          <h3 class="skill-title">${escapeHTML(gap.skill_name)}</h3>
          <span class="badge badge-priority">${escapeHTML(gap.category || 'Analytics Tool')}</span>
        </div>

        <div style="display: flex; gap: 8px; flex-wrap: wrap;">
          <span class="badge badge-custom-profile">📊 In ${gap.frequency || 1} Openings</span>
          <span class="badge badge-gcc">Demand: ${escapeHTML(gap.demand || 'High')}</span>
        </div>

        ${hasUae ? `
          <div class="badge-uae-skill">
            <div style="display: flex; justify-content: space-between; align-items: center; gap: 8px;">
              <span>🇦🇪 Requested in UAE &amp; Dubai Market</span>
              <button type="button" class="btn btn-ghost btn-sm" style="padding: 1px 6px; font-size: 10.5px; color: #92400e;" data-action="switch-view" data-view="uae-dubai">
                View Roles &rarr;
              </button>
            </div>
            ${uaeJobNames ? `<span style="font-weight: 500; font-size: 11px;">Openings: ${escapeHTML(uaeJobNames)}</span>` : ''}
          </div>
        ` : (gccList.length > 0 ? `
          <div class="badge badge-gcc" style="border-radius: var(--radius-xs); padding: 6px 10px;">
            🌍 <strong>GCC Demand:</strong> ${escapeHTML(gccList.join(', '))}
          </div>
        ` : '')}

        <p style="font-size: 12.5px; color: var(--text-secondary); line-height: 1.5;">
          ${escapeHTML(gap.why_it_matters || 'Requested across target analytics openings.')}
        </p>

        <div class="roadmap-box">
          <strong style="display: block; margin-bottom: 3px; color: var(--text-primary);">🎯 Recommended Portfolio Project</strong>
          <span>${escapeHTML(gap.recommended_project || 'Build a showcase analytical template.')}</span>
        </div>

        <div class="skill-actions">
          <a href="${chatGptUrl}" target="_blank" rel="noopener noreferrer" class="btn btn-sm btn-chatgpt">🤖 Ask ChatGPT</a>
          <a href="${ytUrl}" target="_blank" rel="noopener noreferrer" class="btn btn-sm btn-youtube">▶️ YouTube Course</a>
        </div>
      </article>
    `;
  }).join('');
}
