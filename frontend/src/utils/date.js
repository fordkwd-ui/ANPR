export const DATE_PRESETS = [
  { label: 'Today', id: 'today' },
  { label: 'Yesterday', id: 'yesterday' },
  { label: 'Last 7 Days', id: '7d' },
  { label: 'Last 30 Days', id: '30d' },
  { label: 'Last 365 Days', id: '365d' },
  { label: 'Week to Date', id: 'wtd' },
  { label: 'Month to Date', id: 'mtd' },
  { label: 'Year to Date', id: 'ytd' },
  { label: 'Custom Range', id: 'custom' },
];

export function computeDateRange(presetId) {
  const today = new Date();
  today.setHours(23, 59, 59, 999);
  const startOfToday = new Date();
  startOfToday.setHours(0, 0, 0, 0);

  let start = new Date(startOfToday);
  let end = new Date(today);

  if (presetId === 'today') {
    start = startOfToday;
  } else if (presetId === 'yesterday') {
    start = new Date(startOfToday.getTime() - 86400000);
    end = new Date(startOfToday.getTime() - 1);
  } else if (presetId === '7d') {
    start = new Date(startOfToday.getTime() - 6 * 86400000);
  } else if (presetId === '30d') {
    start = new Date(startOfToday.getTime() - 29 * 86400000);
  } else if (presetId === '365d') {
    start = new Date(startOfToday.getTime() - 364 * 86400000);
  } else if (presetId === 'wtd') {
    const dayOfWeek = (today.getDay() + 6) % 7;
    start = new Date(startOfToday.getTime() - dayOfWeek * 86400000);
  } else if (presetId === 'mtd') {
    start = new Date(today.getFullYear(), today.getMonth(), 1);
  } else if (presetId === 'ytd') {
    start = new Date(today.getFullYear(), 0, 1);
  } else {
    return null;
  }

  return { start, end };
}

export function parseUtcDate(dateString) {
  if (!dateString) return new Date();
  if (typeof dateString !== 'string') return new Date(dateString);
  if (!dateString.endsWith('Z') && !/[+-]\d{2}:\d{2}$/.test(dateString)) {
    return new Date(dateString + 'Z');
  }
  return new Date(dateString);
}

export function formatTransitTime(dateString) {
  if (!dateString) return '';
  const date = parseUtcDate(dateString);
  try {
    return (
      date.toLocaleTimeString('en-IN', {
        timeZone: 'Asia/Kolkata',
        hour12: false,
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
      }) + ' IST'
    );
  } catch {
    return (
      date.toLocaleTimeString([], {
        hour12: false,
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
      }) + ' IST'
    );
  }
}

export function formatTimeAgo(dateString) {
  if (!dateString) return '';
  const now = new Date();
  const date = parseUtcDate(dateString);
  const diffSec = Math.max(0, Math.floor((now - date) / 1000));

  if (diffSec < 5) return 'just now';
  if (diffSec < 60) return `${diffSec}s ago`;
  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h ago`;
  return `${Math.floor(diffHr / 24)}d ago`;
}
