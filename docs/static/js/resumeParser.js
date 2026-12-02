import { appState, STORAGE_KEYS, writeJSONStorage } from './state.js';
import { escapeRegex } from './utils.js';

const SKILL_DICTIONARY = [
  'SQL', 'MySQL', 'PostgreSQL', 'MS SQL Server', 'Oracle', 'MongoDB', 'NoSQL', 'Snowflake', 'BigQuery', 'Redshift',
  'Power BI', 'Tableau', 'Looker', 'Qlik', 'Excel', 'Advanced Excel', 'VLOOKUP', 'Pivot Tables', 'Macros', 'VBA',
  'Python', 'R', 'Pandas', 'NumPy', 'Matplotlib', 'Seaborn', 'Scikit-learn', 'Machine Learning', 'Statistics', 'A/B Testing',
  'Business Analysis', 'Requirements Gathering', 'Agile', 'Scrum', 'Jira', 'Confluence', 'SDLC', 'User Stories',
  'Pricing', 'Pricing Strategy', 'Revenue Management', 'Margin Optimization', 'Financial Modeling', 'Variance Analysis', 'Forecasting',
  'MIS Reporting', 'KPI Tracking', 'Process Optimization', 'Operations', 'Root Cause Analysis', 'ETL', 'Data Warehousing', 'Data Modeling',
  'Communication', 'Stakeholder Management', 'Problem Solving', 'Data Visualization', 'Data Cleansing', 'Git'
];

export async function extractTextFromPDF(file) {
  if (!window.pdfjsLib) {
    throw new Error('PDF parser is still loading. Try again in a second or paste text.');
  }
  const arrayBuffer = await file.arrayBuffer();
  const pdf = await window.pdfjsLib.getDocument({ data: arrayBuffer }).promise;
  let fullText = '';

  for (let i = 1; i <= pdf.numPages; i++) {
    const page = await pdf.getPage(i);
    const content = await page.getTextContent();
    fullText += content.items.map(item => item.str).join(' ') + '\n';
  }
  return fullText;
}

export function parseResumeText(text, filename = '') {
  const emailMatch = text.match(/[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}/);
  const email = emailMatch ? emailMatch[0] : '';

  const phoneMatch = text.match(/(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}|\+?91[\s-]?\d{10}|\b\d{10}\b/);
  const phone = phoneMatch ? phoneMatch[0] : '';

  const lines = text.split('\n').map(l => l.trim()).filter(Boolean);
  let name = '';
  for (const line of lines.slice(0, 6)) {
    const lower = line.toLowerCase();
    if (lower.includes('resume') || lower.includes('curriculum') || lower.includes('cv') || lower.includes('@') || lower.includes('http') || /\d{5,}/.test(line)) {
      continue;
    }
    const cleaned = line.replace(/[^a-zA-Z\s]/g, '').trim();
    const words = cleaned.split(/\s+/).filter(Boolean);
    if (words.length >= 2 && words.length <= 4 && cleaned.length >= 4 && cleaned.length <= 35) {
      name = cleaned;
      break;
    }
  }

  if (!name) {
    if (filename && filename !== 'Pasted_Resume') {
      name = filename.replace(/\.[^/.]+$/, '').replace(/[_-]/g, ' ').replace(/resume|cv/gi, '').trim().toUpperCase();
    }
    if (!name && email) {
      name = email.split('@')[0].replace(/[._]/g, ' ').toUpperCase();
    }
    if (!name) name = 'CANDIDATE';
  }

  const matchedSkills = [];
  const lowerText = text.toLowerCase();
  for (const skill of SKILL_DICTIONARY) {
    const regex = new RegExp(`\\b${escapeRegex(skill)}\\b`, 'i');
    if (regex.test(text) || lowerText.includes(skill.toLowerCase())) {
      if (!matchedSkills.includes(skill)) matchedSkills.push(skill);
    }
  }

  let title = 'Data & Business Analyst';
  if (lowerText.includes('pricing') || lowerText.includes('revenue')) {
    title = 'Pricing & Revenue Analyst';
  } else if (lowerText.includes('business analyst') || lowerText.includes('requirements')) {
    title = 'Business Analyst';
  } else if (lowerText.includes('operations') || lowerText.includes('mis')) {
    title = 'Operations & Reporting Analyst';
  } else if (lowerText.includes('machine learning') || lowerText.includes('scikit')) {
    title = 'Data Scientist / ML Analyst';
  }

  return {
    name: name.toUpperCase(),
    email: email || 'candidate@example.com',
    phone: phone || '+91 0000000000',
    title,
    skills: matchedSkills.length > 0 ? matchedSkills : ['SQL', 'Excel', 'Data Analysis', 'Reporting', 'Communication'],
    raw_text: text.slice(0, 1000)
  };
}

export function reScoreJobsForProfile(profile) {
  if (!profile || !profile.skills) return;
  const profileSkillsLower = profile.skills.map(s => s.toLowerCase());

  appState.jobs.forEach(job => {
    const jobText = [
      job.title || '',
      job.description || '',
      ...(job.matched_keywords || []),
      ...(job.missing_keywords || [])
    ].join(' ').toLowerCase();

    const matched = profile.skills.filter(s => jobText.includes(s.toLowerCase()));
    const allKeywords = [...(job.matched_keywords || []), ...(job.missing_keywords || [])];
    const missing = allKeywords.filter(k => {
      const kLower = k.toLowerCase();
      return !profileSkillsLower.some(ps => ps.includes(kLower) || kLower.includes(ps));
    });

    const ratio = allKeywords.length > 0
      ? Math.min(1.0, matched.length / Math.max(2, allKeywords.length * 0.6))
      : 0.7;
    const score = Math.min(98, Math.max(65, Math.round(60 + ratio * 38)));

    job.custom_score = score;
    job.custom_matched = matched.length > 0 ? matched : profile.skills.slice(0, 3);
    job.custom_missing = missing.slice(0, 4);
  });
}

export function saveActiveProfile(profile) {
  appState.activeProfile = profile;
  writeJSONStorage(STORAGE_KEYS.ACTIVE_PROFILE, profile);
  reScoreJobsForProfile(profile);
}

export function clearActiveProfile() {
  try {
    localStorage.removeItem(STORAGE_KEYS.ACTIVE_PROFILE);
  } catch {
    // Ignore storage error
  }
  appState.activeProfile = null;
  appState.parsedStagingProfile = null;
  appState.jobs.forEach(job => {
    delete job.custom_score;
    delete job.custom_matched;
    delete job.custom_missing;
  });
}
