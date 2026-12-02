import { appState, getActiveCandidate } from './state.js';
import {
  confirmJobApplication,
  fetchJobDetail,
  recordPortalLaunch,
  requestQuestionAnswer
} from './api.js';
import {
  copyToClipboard,
  escapeHTML,
  escapeRegex,
  getJobMatched,
  getJobMissing,
  getJobScore,
  getResumeUrl,
  showToast
} from './utils.js';

function buildTailoredPricingSummary(job) {
  const matched = getJobMatched(job);
  const relevant = matched.filter(k =>
    /sql|excel|power bi|pricing|margin|revenue|forecast|financ|analys|model|tableau|python|kpi|report|variance|data|business intelligence/i.test(k)
  );
  const skills = (relevant.length > 0 ? relevant : matched).slice(0, 5);
  const skillsStr = skills.length > 0 ? skills.join(', ') : 'SQL, Advanced Excel, Power BI, and margin optimization';

  return `Led data-driven commercial and pricing analytics, leveraging ${skillsStr} to evaluate customer transaction trends, market demand, and revenue optimization opportunities. Core responsibilities included building automated Power BI executive dashboards and variance reports to monitor pricing KPIs, discount governance, and gross margin realization. Prepared revenue forecasts, scenario models, and sensitivity analyses to deliver data-backed strategic recommendations, while managing custom pricing approval workflows in Jira in close cross-functional collaboration with sales, finance, and operations teams to drive business profitability.`;
}

function buildTailoredPmSummary(job) {
  const matched = getJobMatched(job);
  const relevant = matched.filter(k =>
    /project|manage|operat|kpi|power bi|validat|cleans|qualit|stakeholder|cross-function|process|coordinat|report|excel|jira|scrum|agile|analytics/i.test(k)
  );
  const skills = (relevant.length > 0 ? relevant : matched).slice(0, 5);
  const skillsStr = skills.length > 0 ? skills.join(', ') : 'Power BI, KPI tracking, data validation, and process optimization';

  return `Managed end-to-end data-centric project lifecycles from planning through delivery, coordinating project scopes, delivery schedules, and cross-functional team deliverables. Leveraging ${skillsStr}, developed interactive Power BI operational dashboards to monitor project performance metrics, team productivity, and milestone completion for leadership reviews. Executed comprehensive data validation, cleansing, and quality checks across operational datasets to maintain reporting integrity, alongside root-cause analyses on workflow bottlenecks to streamline turnaround times.`;
}

function buildClientCoverLetter(job) {
  const candidate = getActiveCandidate();
  const title = job.title || 'Analyst';
  const company = job.company || 'Hiring Team';
  const skills = (getJobMatched(job).length > 0 ? getJobMatched(job) : ['SQL', 'Advanced Excel', 'Power BI']).slice(0, 4).join(', ');

  if (candidate.isCustom) {
    return `Dear Hiring Team at ${company},

I am writing to express my strong interest in the ${title} position at ${company}.

As a ${candidate.title} experienced in ${skills}, I bring hands-on capability turning complex data into clear business recommendations and automated reporting workflows.

I welcome the opportunity to discuss how my background aligns with your team's goals.

Sincerely,
${candidate.name}
${candidate.phone} | ${candidate.email}`;
  }

  return `Dear Hiring Team at ${company},

I am writing to express my strong interest in the ${title} opening at ${company}.

With an MBA in Data Analytics and hands-on experience in pricing analytics, reporting, and operational optimization, I bring direct expertise leveraging ${skills} to translate complex datasets into measurable business outcomes.

As a Junior Pricing Analyst at Allianze Infosoft, I led SQL-driven pricing analyses, built Power BI variance dashboards to monitor margins and KPIs, and developed sensitivity models for commercial decisions. Previously, as a Project Management Associate at Global Survey, I managed end-to-end data workflows and cross-functional process improvements.

I would welcome the opportunity to contribute immediately to ${company}.

Sincerely,
${candidate.name}
${candidate.phone} | ${candidate.email}
LinkedIn: ${candidate.linkedin} | GitHub: ${candidate.github}`;
}

export function clientAnswerQuestion(question, job) {
  const q = question.toLowerCase();
  const comp = job.company || 'your organization';
  const title = job.title || 'Analyst';
  const loc = job.location || 'the job location';

  if (q.includes('notice') || q.includes('joining') || q.includes('availability') || q.includes('immediate')) {
    return `My official notice period is 30 days, and I can negotiate an expedited release within 10–15 days if required to join ${comp} promptly.`;
  }
  if (q.includes('salary') || q.includes('ctc') || q.includes('compensation') || q.includes('package') || q.includes('expect')) {
    return 'My expected compensation is 6,00,000 INR (6 LPA), aligned with market benchmarks for this analytical level, and open to discussion based on role scope.';
  }
  if (q.includes('relocat') || q.includes('location') || q.includes('hybrid') || q.includes('on-site') || q.includes('onsite')) {
    return `Yes, I am fully open and ready to relocate or work on-site/hybrid in ${loc} as required by the team.`;
  }
  if (q.includes('visa') || q.includes('sponsorship') || q.includes('authorization') || q.includes('passport')) {
    return 'I am an Indian national holding a valid passport, eligible to work across India immediately and open to employer visa sponsorship for GCC roles.';
  }
  if (q.includes('sql') || q.includes('database') || q.includes('warehouse') || q.includes('etl')) {
    return 'I use SQL Server and T-SQL daily—writing multi-table JOINs, window functions, CTEs, and stored procedure ETL pipelines—and architected a Medallion Architecture (Bronze/Silver/Gold) Star Schema Data Warehouse.';
  }
  if (q.includes('power bi') || q.includes('tableau') || q.includes('dashboard') || q.includes('dax')) {
    return 'At Allianze Infosoft and Global Survey, I built interactive Power BI executive variance and KPI dashboards using custom DAX measures, Power Query transformations, and Star Schema models.';
  }
  if (q.includes('excel') || q.includes('xlookup') || q.includes('pivot') || q.includes('financial model')) {
    return 'I have advanced Excel expertise covering XLOOKUP, INDEX/MATCH, Pivot Tables, Power Query, sensitivity modeling, and automated variance reporting.';
  }
  if (q.includes('why') || q.includes('hire') || q.includes('fit') || q.includes('about yourself')) {
    return `With an MBA in Data Analytics and hands-on analyst experience at Allianze Infosoft and Global Survey, I combine SQL, Power BI, and Advanced Excel execution with commercial pricing and operational context to deliver immediate value as a ${title} at ${comp}.`;
  }
  return `With an MBA in Data Analytics and hands-on experience in SQL, Power BI, and Advanced Excel across pricing and operational analytics, I am well-equipped to take immediate ownership of reporting and insights in this ${title} role at ${comp}.`;
}

export function switchCopilotTab(tabKey) {
  document.querySelectorAll('.copilot-tab-btn').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.copilotTab === tabKey);
  });
  document.querySelectorAll('.copilot-section').forEach(sec => {
    sec.classList.toggle('active', sec.id === `copilot-tab-${tabKey}`);
  });
}

export async function openReviewModal(jobId) {
  const job = appState.jobs.find(j => j.id === jobId);
  if (!job) return;
  appState.currentModalJob = job;

  const candidate = getActiveCandidate();
  const score = getJobScore(job);
  const matched = getJobMatched(job);
  const missing = getJobMissing(job);

  const setText = (id, text) => {
    const el = document.getElementById(id);
    if (el) el.textContent = text;
  };

  setText('modal-job-title', `${job.title} — ${job.company}`);
  setText('modal-ats-score-pill', `🎯 ${candidate.isCustom ? 'CV' : 'ATS'} Match: ${score}%`);
  setText('modal-platform-val', job.source || 'Direct Portal');
  setText('modal-date-val', job.posted_date || (job.days_ago === 0 ? 'Today' : `${job.days_ago}d ago`));
  setText('modal-exp-val', job.experience_req || '0-2 Yrs');
  setText('modal-location-val', job.location || 'India');

  const shortLoc = (job.location || 'Job Location').split(',')[0].trim();
  setText('quick-copy-job-loc', `${shortLoc} 📋`);
  setText('qc-name-val', `${candidate.name} 📋`);
  setText('qc-email-val', `${candidate.email.slice(0, 16)}... 📋`);
  setText('qc-phone-val', `${candidate.phone} 📋`);

  const pathInput = document.getElementById('copilot-resume-path');
  if (pathInput) pathInput.value = candidate.masterResumePath;

  const respPricing = document.getElementById('tailored-resp-pricing');
  if (respPricing) respPricing.value = buildTailoredPricingSummary(job);

  const respPm = document.getElementById('tailored-resp-pm');
  if (respPm) respPm.value = buildTailoredPmSummary(job);

  const coverEl = document.getElementById('modal-cover-letter');
  if (coverEl) {
    coverEl.value = buildClientCoverLetter(job);
    if (!candidate.isCustom) {
      fetchJobDetail(job.id).then(detail => {
        if (detail?.cover_letter && appState.currentModalJob?.id === job.id) {
          coverEl.value = detail.cover_letter;
        }
      });
    }
  }

  // Right pane metrics & keyword gaps
  setText('right-pane-ats-score', `${score}%`);
  setText('right-pane-match-label', score >= 90 ? '✓ High Recruiter Visibility' : '✓ Good Alignment');
  setText('right-pane-gap-count', `${missing.length} ${missing.length === 1 ? 'Gap' : 'Gaps'}`);
  setText('good-skills-count', `${matched.length} Matched`);
  setText('gap-skills-count', `${missing.length} ${missing.length === 1 ? 'Gap' : 'Gaps'}`);

  const goodList = document.getElementById('good-keywords-list');
  if (goodList) {
    goodList.innerHTML = matched.length > 0
      ? matched.map(m => `<span class="kw-chip kw-matched">✓ ${escapeHTML(m)}</span>`).join('')
      : '<span style="font-size: 12px; color: var(--text-muted);">No direct taxonomy keywords detected.</span>';
  }

  const gapList = document.getElementById('gap-keywords-list');
  if (gapList) {
    gapList.innerHTML = missing.length > 0
      ? missing.map(m => `<span class="kw-chip kw-missing">⚠️ ${escapeHTML(m)}</span>`).join('')
      : '<span style="font-size: 12px; font-weight: 700; color: var(--success-dark);">🎉 Full keyword coverage! No critical gaps identified.</span>';
  }

  const jdBox = document.getElementById('right-pane-jd-text');
  if (jdBox) {
    let rawJD = escapeHTML(job.description || 'No description provided.');
    matched.forEach(m => {
      if (m && m.length > 2) {
        const re = new RegExp(`\\b(${escapeRegex(m)})\\b`, 'gi');
        rawJD = rawJD.replace(re, '<mark style="background:#dcfce7;color:#166534;font-weight:700;padding:1px 3px;border-radius:3px;">$1</mark>');
      }
    });
    missing.forEach(m => {
      if (m && m.length > 2) {
        const re = new RegExp(`\\b(${escapeRegex(m)})\\b`, 'gi');
        rawJD = rawJD.replace(re, '<mark style="background:#fef3c7;color:#92400e;font-weight:700;padding:1px 3px;border-radius:3px;">$1</mark>');
      }
    });
    jdBox.innerHTML = rawJD;
  }

  const dlBtn = document.getElementById('modal-download-cv');
  if (dlBtn) {
    dlBtn.href = getResumeUrl(job.tailored_pdf_path || 'Aksam_Akbar_Resume.pdf', true);
  }

  const portalBtn = document.getElementById('modal-launch-portal-btn');
  if (portalBtn) {
    portalBtn.href = job.url || '#';
  }

  // Reset AI Q&A fields and show Quick Fill tab
  const qInput = document.getElementById('copilot-custom-question');
  const aOut = document.getElementById('copilot-answer-output');
  const copyAnsBtn = document.getElementById('copilot-copy-answer-btn');
  if (qInput) qInput.value = '';
  if (aOut) aOut.style.display = 'none';
  if (copyAnsBtn) copyAnsBtn.style.display = 'none';
  switchCopilotTab('quickfill');

  document.getElementById('review-modal')?.classList.add('open');
}

export function closeReviewModal() {
  document.getElementById('review-modal')?.classList.remove('open');
  appState.currentModalJob = null;
}

export async function solveCopilotQuestion() {
  const input = document.getElementById('copilot-custom-question');
  const question = input?.value?.trim();
  const job = appState.currentModalJob;

  if (!question || !job) {
    showToast('⚠️ Enter a screening question first.');
    return;
  }

  const outArea = document.getElementById('copilot-answer-output');
  const copyBtn = document.getElementById('copilot-copy-answer-btn');
  if (outArea) {
    outArea.style.display = 'block';
    outArea.value = 'Generating tailored answer...';
  }

  const apiAnswer = await requestQuestionAnswer(question, job.id);
  const answer = apiAnswer || clientAnswerQuestion(question, job);
  if (outArea) outArea.value = answer;
  if (copyBtn) copyBtn.style.display = 'inline-flex';
}

export function solveQuestionInChatGPT() {
  const input = document.getElementById('copilot-custom-question');
  const question = input?.value?.trim() || 'Why are you the right candidate for this position?';
  const job = appState.currentModalJob || {};
  const candidate = getActiveCandidate();

  const prompt = `Act as ${candidate.name}, applying for ${job.title || 'Data / Business Analyst'} at ${job.company || 'the company'}. Answer this screening question in 3-4 crisp sentences:\n\n"${question}"\n\nProfile: ${candidate.title}, Skills: ${candidate.skills.slice(0, 10).join(', ')}.`;
  window.open(`https://chatgpt.com/?q=${encodeURIComponent(prompt)}`, '_blank', 'noopener,noreferrer');
}

export function handlePortalLaunch(event) {
  const job = appState.currentModalJob;
  if (!job || !job.url || !job.url.startsWith('http')) {
    if (event) event.preventDefault();
    showToast('⚠️ No direct portal URL found for this opening.');
    return;
  }
  recordPortalLaunch(job.id);
}

export async function confirmModalSubmission(onRefresh) {
  const job = appState.currentModalJob;
  if (!job) return;
  const confirmed = window.confirm(`Confirm submission for ${job.title} at ${job.company}?\n\nThis logs the application and updates your daily quota.`);
  if (!confirmed) return;

  await confirmJobApplication(job);
  closeReviewModal();
  showToast(`✅ Recorded application for ${escapeHTML(job.title)} at ${escapeHTML(job.company)}.`);
  if (onRefresh) await onRefresh();
}

export function copyQuickField(fieldKey) {
  const candidate = getActiveCandidate();
  const job = appState.currentModalJob;
  const map = {
    name: [candidate.name, 'Full Name'],
    email: [candidate.email, 'Email'],
    phone: [candidate.phone, 'Phone'],
    linkedin: [candidate.linkedin, 'LinkedIn URL'],
    github: [candidate.github, 'GitHub URL'],
    location: [job?.location || candidate.location, 'Job Location']
  };
  const pair = map[fieldKey];
  if (pair) copyToClipboard(pair[0], pair[1]);
}
