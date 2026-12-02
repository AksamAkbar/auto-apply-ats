import { appState, STORAGE_KEYS, readJSONStorage, writeJSONStorage } from './state.js';
import { isStaticHost } from './utils.js';

async function fetchWithStaticFallback(apiPath, staticPath) {
  if (!isStaticHost()) {
    try {
      const res = await fetch(apiPath);
      if (res.ok) return await res.json();
    } catch {
      // Fallback to static JSON below
    }
  }
  const staticRes = await fetch(staticPath);
  if (!staticRes.ok) {
    throw new Error(`Failed to fetch ${staticPath} (${staticRes.status})`);
  }
  return await staticRes.json();
}

export async function fetchSystemStatus() {
  const data = await fetchWithStaticFallback('/api/status', './data/status.json');
  const localApplied = readJSONStorage(STORAGE_KEYS.APPLIED_JOBS, []);
  const overrides = readJSONStorage(STORAGE_KEYS.STATUS_OVERRIDES, {});
  const quota = data.quota || { current_count: localApplied.length, daily_cap: 15 };
  const appliedCountToday = Math.max(quota.current_count || 0, localApplied.length);
  const metrics = data.metrics || { ready_for_review: 0, applied_total: 0, interviews: 0 };

  const localInterviewCount = Object.values(overrides).filter(s => s === 'interview').length;

  appState.statusData = {
    quota: {
      ...quota,
      current_count: appliedCountToday,
      daily_cap: quota.daily_cap || 15
    },
    metrics: {
      ...metrics,
      applied_total: Math.max(metrics.applied_total || 0, localApplied.length),
      interviews: Math.max(metrics.interviews || 0, localInterviewCount)
    }
  };
  return appState.statusData;
}

export async function fetchJobsList() {
  const data = await fetchWithStaticFallback('/api/jobs', './data/jobs.json');
  const jobs = data.jobs || [];
  const localApplied = readJSONStorage(STORAGE_KEYS.APPLIED_JOBS, []);
  const overrides = readJSONStorage(STORAGE_KEYS.STATUS_OVERRIDES, {});

  jobs.forEach(job => {
    if (overrides[job.id]) {
      job.status = overrides[job.id];
    } else if (localApplied.includes(job.id) && job.status === 'ready_for_review') {
      job.status = 'applied';
    }
  });

  appState.jobs = jobs;
  return jobs;
}

export async function fetchSkillGapsList() {
  const data = await fetchWithStaticFallback('/api/skill-gaps', './data/skill_gaps.json');
  const gaps = data.skill_gaps || [];
  const localCompleted = readJSONStorage(STORAGE_KEYS.COMPLETED_SKILLS, []);

  appState.skillGaps = gaps.map(g => ({
    ...g,
    is_completed: Boolean(g.is_completed || localCompleted.includes(g.skill_name))
  }));
  return appState.skillGaps;
}

export async function fetchJobDetail(jobId) {
  if (isStaticHost()) return null;
  try {
    const res = await fetch(`/api/jobs/${encodeURIComponent(jobId)}`);
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
}

export async function runLiveJobScan() {
  const res = await fetch('/api/search', { method: 'POST', credentials: 'omit' });
  if (!res.ok) throw new Error(`Scan failed (${res.status})`);
  return await res.json();
}

export async function recordPortalLaunch(jobId) {
  if (isStaticHost()) return;
  try {
    await fetch(`/api/jobs/${encodeURIComponent(jobId)}/apply`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ notes: 'Copilot Assistant Active' })
    });
  } catch {
    // Non-blocking background sync
  }
}

export async function confirmJobApplication(job) {
  const localApplied = readJSONStorage(STORAGE_KEYS.APPLIED_JOBS, []);
  if (!localApplied.includes(job.id)) {
    localApplied.push(job.id);
    writeJSONStorage(STORAGE_KEYS.APPLIED_JOBS, localApplied);
  }
  const overrides = readJSONStorage(STORAGE_KEYS.STATUS_OVERRIDES, {});
  overrides[job.id] = 'applied';
  writeJSONStorage(STORAGE_KEYS.STATUS_OVERRIDES, overrides);
  job.status = 'applied';

  if (!isStaticHost()) {
    try {
      await fetch(`/api/jobs/${encodeURIComponent(job.id)}/confirm-applied`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ notes: 'Confirmed submitted via Copilot' })
      });
    } catch {
      // Static fallback already persisted above
    }
  }
}

export async function persistJobStatus(jobId, newStatus) {
  const overrides = readJSONStorage(STORAGE_KEYS.STATUS_OVERRIDES, {});
  overrides[jobId] = newStatus;
  writeJSONStorage(STORAGE_KEYS.STATUS_OVERRIDES, overrides);

  const target = appState.jobs.find(j => j.id === jobId);
  if (target) target.status = newStatus;

  if (!isStaticHost()) {
    try {
      await fetch(`/api/jobs/${encodeURIComponent(jobId)}/status`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status: newStatus })
      });
    } catch {
      // Local override already saved
    }
  }
}

export async function persistSkillCompletion(skillName, isCompleted) {
  const target = appState.skillGaps.find(s => s.skill_name.toLowerCase() === skillName.toLowerCase());
  if (target) target.is_completed = isCompleted;

  let localCompleted = readJSONStorage(STORAGE_KEYS.COMPLETED_SKILLS, []);
  if (isCompleted) {
    if (!localCompleted.includes(skillName)) localCompleted.push(skillName);
  } else {
    localCompleted = localCompleted.filter(s => s.toLowerCase() !== skillName.toLowerCase());
  }
  writeJSONStorage(STORAGE_KEYS.COMPLETED_SKILLS, localCompleted);

  if (!isStaticHost()) {
    try {
      await fetch(`/api/skill-gaps/${encodeURIComponent(skillName)}/toggle`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ is_completed: isCompleted })
      });
    } catch {
      // Saved locally
    }
  }
}

export async function requestQuestionAnswer(question, jobId) {
  if (isStaticHost()) return null;
  try {
    const res = await fetch('/api/copilot/answer-question', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, job_id: jobId })
    });
    if (!res.ok) return null;
    const data = await res.json();
    return data.answer || null;
  } catch {
    return null;
  }
}

export async function sendDailyDigestApi(recipient = 'aksamakbar@gmail.com') {
  const res = await fetch('/api/send-digest', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ recipient })
  });
  return await res.json();
}
