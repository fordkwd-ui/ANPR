export const VEHICLE_TYPE_OPTIONS = [
  { value: 'car', label: 'Car' },
  { value: 'motorcycle', label: 'Motorcycle' },
  { value: 'auto_rickshaw', label: 'Auto Rickshaw' },
  { value: 'van', label: 'Van' },
  { value: 'bus', label: 'Bus' },
  { value: 'truck', label: 'Truck' },
  { value: 'unknown', label: 'Unknown' },
];

const VEHICLE_LABELS = Object.fromEntries(
  VEHICLE_TYPE_OPTIONS.map((item) => [item.value, item.label])
);

export function normalizeVehicleType(value) {
  if (!value) return 'unknown';
  const cleaned = String(value).trim().toLowerCase().replace(/[\s-]+/g, '_');
  if (cleaned === 'other') return 'unknown';
  if (cleaned === 'bike' || cleaned === 'two_wheeler') return 'motorcycle';
  if (cleaned === 'tricycle') return 'auto_rickshaw';
  if (cleaned === 'pickup') return 'truck';
  if (VEHICLE_LABELS[cleaned]) return cleaned;
  return 'unknown';
}

export function formatVehicleType(value) {
  const normalized = normalizeVehicleType(value);
  return VEHICLE_LABELS[normalized] || 'Unknown';
}
