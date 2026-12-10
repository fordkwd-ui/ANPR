export const API_BASE = import.meta.env.VITE_API_BASE ?? '';

export const WS_BASE =
  import.meta.env.VITE_WS_BASE ??
  (window.location.protocol === 'https:'
    ? `wss://${window.location.host}`
    : `ws://${window.location.host}`);

export function getPhotoUrl(detection, kind) {
  if (!detection || !detection.thumbnails) return null;
  let raw = detection.thumbnails[kind] || null;
  if (!raw && kind === 'vehicle') {
    raw = detection.thumbnails.scene || null;
  }
  if (!raw && kind === 'cargo') {
    raw = detection.thumbnails.load_thumb || null;
  }
  if (!raw) return null;
  return raw.startsWith('/') ? `${API_BASE}${raw}` : raw;
}

export async function downloadEvidencePhotos(detection, showToast) {
  if (!detection) return;
  const items = [
    { key: 'plate', label: '1_plate_image' },
    { key: 'vehicle', label: '2_full_vehicle_image' },
    { key: 'load_thumb', label: '3_cargo_view' },
  ];
  let downloadedCount = 0;
  for (const item of items) {
    const url = getPhotoUrl(detection, item.key);
    if (url) {
      downloadedCount++;
      const a = document.createElement('a');
      a.href = url;
      a.download = `Pass_${String(detection.day_serial).padStart(3, '0')}_${detection.plate || detection.plate_raw}_${item.label}.jpg`;
      a.target = '_blank';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      await new Promise((r) => setTimeout(r, 200));
    }
  }
  if (downloadedCount > 0) {
    showToast?.(`Downloaded ${downloadedCount} evidence photos for Pass #${detection.day_serial}`);
  } else {
    alert('No high-resolution evidence photos available to download for this pass.');
  }
}
