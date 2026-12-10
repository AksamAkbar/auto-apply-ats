import { appState } from '../state.js';
import { getJobMatched, getJobScore, isIndiaLocation } from '../utils.js';
import { createJobCardHTML } from './jobCard.js';

function matchesLocationFilter(location, locFilter) {
  if (!isIndiaLocation(location)) return false;
  if (locFilter === 'all') return true;
  const loc = (location || '').toLowerCase();
  if (locFilter === 'kerala') {
    return ['kochi', 'cochin', 'kerala', 'trivandrum', 'calicut', 'kozhikode'].some(k => loc.includes(k));
  }
  if (locFilter === 'delhi') {
    return ['delhi', 'ncr', 'gurgaon', 'gurugram', 'noida'].some(k => loc.includes(k));
  }
  return loc.includes(locFilter);
}

function matchesSearchQuery(job, query) {
  if (!query) return true;
  const q = query.toLowerCase();
  const haystack = [
    job.title,
    job.company,
    job.location,
    job.source,
    job.description,
    ...getJobMatched(job)
  ].join(' ').toLowerCase();
  return haystack.includes(q);
}

export function renderDashboardKPIs() {
  const readyIndiaJobs = appState.jobs.filter(
    j => !['applied', 'interview', 'offer', 'rejected'].includes(j.status) && isIndiaLocation(j.location)
  );
  const trackedJobs = appState.jobs.filter(j => ['applied', 'interview', 'offer', 'rejected'].includes(j.status));
  const interviewCount = trackedJobs.filter(j => j.status === 'interview').length;

  const quota = appState.statusData.quota || { current_count: 0, daily_cap: 15 };
  const cap = quota.daily_cap || 15;
  const todayCount = Math.max(quota.current_count || 0, 0);
  const pct = Math.min(100, Math.round((todayCount / cap) * 100));

  const readyCount = readyIndiaJobs.length;
  const totalApplied = Math.max(trackedJobs.length, appState.statusData.metrics?.applied_total || 0);
  const totalInterviews = Math.max(interviewCount, appState.statusData.metrics?.interviews || 0);

  const setText = (id, val) => {
    const el = document.getElementById(id);
    if (el) el.textContent = val;
  };

  setText('stat-ready', readyCount);
  setText('stat-today', `${todayCount} / ${cap}`);
  setText('stat-applied', totalApplied);
  setText('stat-interviews', totalInterviews);
  setText('quota-text', `${todayCount} / ${cap}`);
  setText('nav-count-review', readyCount);
  setText('nav-count-tracker', totalApplied);

  const quotaBar = document.getElementById('quota-bar');
  if (quotaBar) quotaBar.style.width = `${pct}%`;
}

export function renderDashboardJobs() {
  const container = document.getElementById('jobs-grid');
  if (!container) return;

  const { role, location, freshness, sort, search } = appState.filters;

  const filtered = appState.jobs.filter(job => {
    if (['applied', 'interview', 'offer', 'rejected'].includes(job.status)) return false;
    if (freshness === 'hot' && job.is_hot !== 1 && job.days_ago !== undefined && job.days_ago > 1) return false;
    if (role !== 'all' && !(job.title || '').toLowerCase().includes(role)) return false;
    if (!matchesLocationFilter(job.location, location)) return false;
    if (!matchesSearchQuery(job, search)) return false;
    return true;
  });

  filtered.sort((a, b) => {
    if (sort === 'score') {
      return getJobScore(b) - getJobScore(a);
    }
    if (sort === 'newest') {
      return (a.days_ago ?? 99) - (b.days_ago ?? 99) || getJobScore(b) - getJobScore(a);
    }
    const prioA = a.location_priority || 5;
    const prioB = b.location_priority || 5;
    if (prioA !== prioB) return prioA - prioB;
    return getJobScore(b) - getJobScore(a);
  });

  const countPill = document.getElementById('review-result-count');
  if (countPill) countPill.textContent = `${filtered.length} opening${filtered.length === 1 ? '' : 's'}`;

  const clearBtn = document.getElementById('clear-filters-btn');
  const hasFilters = role !== 'all' || location !== 'all' || freshness !== 'all' || Boolean(search);
  if (clearBtn) clearBtn.style.display = hasFilters ? 'inline-flex' : 'none';

  if (filtered.length === 0) {
    container.innerHTML = `
      <div class="empty-state">
        <h3>No matching openings in this view</h3>
        <p>Adjust your search or filters, or run a fresh scan matching 0–2 YOE and &le;7 day criteria.</p>
        <button type="button" class="btn btn-primary" data-action="scan-jobs">⚡ Scan Fresh Openings</button>
      </div>
    `;
    return;
  }

  container.innerHTML = filtered.map(job => createJobCardHTML(job)).join('');
}
