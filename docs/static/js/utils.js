let toastTimer = null;

export function escapeHTML(str) {
  if (str === null || str === undefined) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

export function escapeRegex(str) {
  return String(str).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

export function isStaticHost() {
  const { hostname, protocol, port } = window.location;
  return hostname.includes('github.io') || protocol === 'file:' || (!port && hostname !== 'localhost' && hostname !== '127.0.0.1');
}

export function showToast(message) {
  let toast = document.getElementById('app-toast');
  if (!toast) {
    toast = document.createElement('div');
    toast.id = 'app-toast';
    toast.className = 'app-toast';
    document.body.appendChild(toast);
  }
  toast.innerHTML = message;
  toast.classList.add('show');

  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    toast.classList.remove('show');
  }, 4000);
}

export async function copyToClipboard(text, label = 'Text') {
  if (!text) {
    showToast(`⚠️ Nothing to copy for ${escapeHTML(label)}.`);
    return;
  }
  try {
    await navigator.clipboard.writeText(text);
    showToast(`📋 Copied ${escapeHTML(label)} to clipboard.`);
  } catch {
    showToast(`⚠️ Clipboard unavailable. Please copy ${escapeHTML(label)} manually.`);
  }
}

export function getResumeUrl(filename, download = false) {
  const safeName = filename || 'Aksam_Akbar_Resume.pdf';
  if (isStaticHost()) {
    return `./resumes/${encodeURIComponent(safeName)}`;
  }
  return `/api/resumes/${encodeURIComponent(safeName)}${download ? '?download=true' : ''}`;
}

export function getJobScore(job) {
  if (!job) return 0;
  return job.custom_score !== undefined ? job.custom_score : (job.tailored_score || 92);
}

export function getJobMatched(job) {
  if (!job) return [];
  return job.custom_matched !== undefined ? job.custom_matched : (job.matched_keywords || []);
}

export function getJobMissing(job) {
  if (!job) return [];
  return job.custom_missing !== undefined ? job.custom_missing : (job.missing_keywords || []);
}

export function isUaeOrDubaiLocation(location) {
  const loc = (location || '').toLowerCase();
  return [
    'dubai',
    'abu dhabi',
    'sharjah',
    'ajman',
    'ras al khaimah',
    'fujairah',
    'umm al quwain',
    'uae',
    'united arab emirates'
  ].some(token => loc.includes(token));
}

export function isGccLocation(location) {
  const loc = (location || '').toLowerCase();
  return isUaeOrDubaiLocation(loc) || [
    'saudi',
    'riyadh',
    'jeddah',
    'qatar',
    'doha',
    'oman',
    'muscat',
    'kuwait',
    'bahrain'
  ].some(token => loc.includes(token));
}

export function isIndiaLocation(location) {
  return !isGccLocation(location);
}

export function skillCardDomId(skillName) {
  return `skill-card-${String(skillName || '').replace(/[^a-zA-Z0-9]/g, '_')}`;
}
