import { appState } from '../state.js';
import { getJobMatched } from '../utils.js';
import { createJobCardHTML } from './jobCard.js';

const TRACKED_STATUSES = ['applied', 'interview', 'offer', 'rejected'];

export function renderTrackerView() {
  const container = document.getElementById('tracker-grid');
  if (!container) return;

  const stage = appState.trackerStage || 'all';
  const query = (appState.filters.search || '').toLowerCase();

  document.querySelectorAll('#tracker-stage-pills .pill-filter').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.stage === stage);
  });

  const tracked = appState.jobs.filter(job => {
    if (!TRACKED_STATUSES.includes(job.status)) return false;
    if (stage !== 'all' && job.status !== stage) return false;
    if (query) {
      const hay = [job.title, job.company, job.location, ...getJobMatched(job)].join(' ').toLowerCase();
      if (!hay.includes(query)) return false;
    }
    return true;
  });

  if (tracked.length === 0) {
    container.innerHTML = `
      <div class="empty-state">
        <h3>No applications in this stage yet</h3>
        <p>Review openings in the Apply Hub and confirm submitted applications to archive them here with their tailored CV.</p>
        <button type="button" class="btn btn-primary" data-action="switch-view" data-view="review">🎯 Go to Apply Hub</button>
      </div>
    `;
    return;
  }

  container.innerHTML = tracked.map(job => createJobCardHTML(job, { trackerMode: true })).join('');
}
