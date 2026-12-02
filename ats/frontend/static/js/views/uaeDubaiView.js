import { appState } from '../state.js';
import {
  escapeHTML,
  getJobMatched,
  getJobMissing,
  getJobScore,
  isUaeOrDubaiLocation
} from '../utils.js';
import { createJobCardHTML } from './jobCard.js';

const TRACKED_STATUSES = ['applied', 'interview', 'offer', 'rejected'];
const UAE_TILE_LIMIT = 12;

export function getEligibleUaeDubaiJobs() {
  return appState.jobs.filter(job => {
    if (TRACKED_STATUSES.includes(job.status)) return false;
    if (!isUaeOrDubaiLocation(job.location)) return false;
    return getJobScore(job) > 80;
  });
}

export function isUaeDubaiSkill(gap, uaeJobs) {
  const gccList = gap.gcc_countries || [];
  const inGccUae = Boolean(gap.is_uae_dubai) || gccList.some(c => isUaeOrDubaiLocation(c));
  const skillLower = (gap.skill_name || '').toLowerCase();
  const inUaeJob = uaeJobs.some(job =>
    getJobMissing(job).some(k => k.toLowerCase() === skillLower || k.toLowerCase().includes(skillLower))
  );
  return inGccUae || inUaeJob;
}

export function renderUaeDubaiView() {
  const eligible = getEligibleUaeDubaiJobs();
  const navPill = document.getElementById('nav-count-uae');
  if (navPill) navPill.textContent = Math.min(UAE_TILE_LIMIT, eligible.length);

  const container = document.getElementById('uae-jobs-grid');
  if (!container) return;

  const { role, freshness, sort } = appState.uaeFilters;
  const query = (appState.filters.search || '').toLowerCase();

  let filtered = eligible.filter(job => {
    if (freshness === 'hot' && job.is_hot !== 1 && job.days_ago !== undefined && job.days_ago > 1) {
      return false;
    }
    if (role !== 'all') {
      const titleLower = (job.title || '').toLowerCase();
      if (role === 'pricing') {
        if (!titleLower.includes('pricing') && !titleLower.includes('revenue')) return false;
      } else if (role === 'product') {
        if (!titleLower.includes('product') && !titleLower.includes('bi ') && !titleLower.includes('intelligence')) return false;
      } else if (!titleLower.includes(role)) {
        return false;
      }
    }
    if (query) {
      const hay = [
        job.title,
        job.company,
        job.location,
        job.description,
        ...getJobMatched(job),
        ...getJobMissing(job)
      ].join(' ').toLowerCase();
      if (!hay.includes(query)) return false;
    }
    return true;
  });

  filtered.sort((a, b) => {
    if (sort === 'score') {
      return getJobScore(b) - getJobScore(a) || (a.days_ago ?? 99) - (b.days_ago ?? 99);
    }
    return (a.days_ago ?? 99) - (b.days_ago ?? 99) || getJobScore(b) - getJobScore(a);
  });

  const displayJobs = filtered.slice(0, UAE_TILE_LIMIT);

  // Compute UAE & Dubai skill gaps linked to these openings
  const uaeSkills = appState.skillGaps.filter(g => isUaeDubaiSkill(g, eligible));
  const hotCount = displayJobs.filter(j => j.is_hot === 1 || (j.days_ago !== undefined && j.days_ago <= 1)).length;

  const setText = (id, val) => {
    const el = document.getElementById(id);
    if (el) el.textContent = val;
  };
  setText('uae-stat-count', `${displayJobs.length} / ${UAE_TILE_LIMIT}`);
  setText('uae-stat-hot', hotCount);
  setText('uae-stat-gaps', uaeSkills.length);
  setText('uae-result-count', `${displayJobs.length} of ${UAE_TILE_LIMIT} tiles`);

  const clearBtn = document.getElementById('uae-clear-filters-btn');
  const hasFilters = role !== 'all' || freshness !== 'all' || Boolean(query);
  if (clearBtn) clearBtn.style.display = hasFilters ? 'inline-flex' : 'none';

  // Render linked UAE/Dubai skill chips
  const skillsBar = document.getElementById('uae-linked-skills-bar');
  if (skillsBar) {
    const missingFromDisplay = [];
    displayJobs.forEach(j => {
      getJobMissing(j).forEach(k => {
        if (!missingFromDisplay.some(x => x.toLowerCase() === k.toLowerCase())) {
          missingFromDisplay.push(k);
        }
      });
    });
    uaeSkills.forEach(g => {
      if (!missingFromDisplay.some(x => x.toLowerCase() === g.skill_name.toLowerCase())) {
        missingFromDisplay.push(g.skill_name);
      }
    });

    skillsBar.innerHTML = missingFromDisplay.length > 0
      ? missingFromDisplay.slice(0, 10).map(skill => `
          <button type="button" class="kw-chip kw-missing kw-chip-link" data-action="open-uae-skill-gap" data-skill-name="${escapeHTML(skill)}">
            🇦🇪 ${escapeHTML(skill)} &rarr;
          </button>
        `).join('')
      : '<span style="font-size: 12px; color: var(--text-muted);">Click "View All UAE &amp; Dubai Skill Gaps" to explore GCC cloud &amp; BI skills.</span>';
  }

  if (displayJobs.length === 0) {
    container.innerHTML = `
      <div class="empty-state">
        <h3>No UAE or Dubai openings (&gt;80% ATS) match your current filter</h3>
        <p>Reset filters or run a fresh scan to pull the latest Dubai &amp; UAE postings.</p>
        <button type="button" class="btn btn-primary" data-action="scan-jobs">⚡ Scan Fresh Openings</button>
      </div>
    `;
    return;
  }

  container.innerHTML = displayJobs
    .map(job => createJobCardHTML(job, { showUaeSkillLink: true }))
    .join('');
}
