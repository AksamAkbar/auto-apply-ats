export const DEFAULT_CANDIDATE = {
  name: 'Aksam Akbar',
  title: 'Business & Data Analyst',
  email: 'aksamakbar@gmail.com',
  phone: '+91 9539060872',
  location: 'Kochi, India (Open to India & GCC)',
  linkedin: 'https://linkedin.com/in/aksamakbar',
  github: 'https://github.com/aksamakbar',
  education: 'MBA in Data Analytics (Pondicherry University, 2024)',
  noticePeriod: '30 Days (Negotiable for early release)',
  expectedCtc: '6,00,000 INR (6 LPA)',
  masterResumePath: 'C:\\Users\\aksam\\Desktop\\aksamakbar-main\\ats\\storage\\resumes\\Aksam_Akbar_Resume.pdf',
  skills: [
    'SQL', 'Advanced Excel', 'Power BI', 'Python', 'Tableau',
    'Pricing Strategy', 'Margin Optimization', 'Revenue Forecasting',
    'Variance Analysis', 'MIS Reporting', 'KPI Tracking', 'Jira', 'ETL'
  ]
};

export const STORAGE_KEYS = {
  APPLIED_JOBS: 'aksam_applied_jobs',
  STATUS_OVERRIDES: 'aksam_status_overrides',
  COMPLETED_SKILLS: 'aksam_completed_skills',
  ACTIVE_PROFILE: 'active_candidate_profile'
};

export const appState = {
  activeView: 'review',
  jobs: [],
  skillGaps: [],
  statusData: {
    quota: { current_count: 0, daily_cap: 15, remaining: 15 },
    metrics: { ready_for_review: 0, applied_total: 0, interviews: 0 }
  },
  filters: {
    role: 'all',
    location: 'all',
    freshness: 'all',
    sort: 'priority',
    search: ''
  },
  uaeFilters: {
    role: 'all',
    freshness: 'all',
    sort: 'newest'
  },
  trackerStage: 'all',
  skillFilter: 'all',
  highlightedSkill: null,
  activeProfile: null,
  parsedStagingProfile: null,
  currentModalJob: null
};

export function readJSONStorage(key, fallback) {
  try {
    const raw = localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch {
    return fallback;
  }
}

export function writeJSONStorage(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch (err) {
    console.error('Storage write failed:', err);
  }
}

export function loadSavedProfile() {
  appState.activeProfile = readJSONStorage(STORAGE_KEYS.ACTIVE_PROFILE, null);
}

export function getActiveCandidate() {
  if (appState.activeProfile && appState.activeProfile.name) {
    return {
      ...DEFAULT_CANDIDATE,
      name: appState.activeProfile.name,
      title: appState.activeProfile.title || DEFAULT_CANDIDATE.title,
      email: appState.activeProfile.email || DEFAULT_CANDIDATE.email,
      phone: appState.activeProfile.phone || DEFAULT_CANDIDATE.phone,
      skills: appState.activeProfile.skills || DEFAULT_CANDIDATE.skills,
      isCustom: true
    };
  }
  return { ...DEFAULT_CANDIDATE, isCustom: false };
}
