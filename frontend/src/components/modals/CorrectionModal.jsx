import React from 'react';
import { X } from 'lucide-react';
import { VEHICLE_TYPE_OPTIONS, normalizeVehicleType } from '@/utils/vehicle';

export function CorrectionModal({
  detection,
  correctionForm,
  setCorrectionForm,
  onClose,
  onSubmit,
}) {
  if (!detection) return null;

  return (
    <div className="gov-modal-backdrop" onClick={onClose}>
      <div className="gov-modal-box" onClick={(e) => e.stopPropagation()}>
        <div className="gov-modal-header">
          <h3 style={{ fontSize: '0.95rem', fontWeight: 700, color: '#0F172A' }}>
            Manual Inspection &amp; Review — Pass #{String(detection.day_serial || detection.id).padStart(3, '0')}
          </h3>
          <button className="btn-gov-icon" onClick={onClose}>
            <X size={16} />
          </button>
        </div>
        <form onSubmit={onSubmit}>
          <div className="gov-modal-body">
            <div>
              <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-secondary)', marginBottom: '0.35rem' }}>
                License Plate (HSRP)
              </label>
              <input
                type="text"
                className="gov-search-input"
                value={correctionForm.plate}
                onChange={(e) => setCorrectionForm({ ...correctionForm, plate: e.target.value.toUpperCase() })}
                required
              />
            </div>
            <div>
              <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-secondary)', marginBottom: '0.35rem' }}>
                Vehicle Type
              </label>
              <select
                className="gov-select-control"
                style={{ width: '100%' }}
                value={normalizeVehicleType(correctionForm.vehicle_type)}
                onChange={(e) => setCorrectionForm({ ...correctionForm, vehicle_type: e.target.value })}
              >
                {VEHICLE_TYPE_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label style={{ display: 'block', fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-secondary)', marginBottom: '0.35rem' }}>
                Cargo Type
              </label>
              <select
                className="gov-select-control"
                style={{ width: '100%' }}
                value={correctionForm.load_type}
                onChange={(e) => setCorrectionForm({ ...correctionForm, load_type: e.target.value })}
              >
                <option value="timber_logs">Timber Logs</option>
                <option value="bamboo">Bamboo</option>
                <option value="sand">Sand / Mineral</option>
                <option value="stone_gravel">Stone / Gravel</option>
                <option value="bags">Agricultural Bags</option>
                <option value="empty">Empty Bed</option>
              </select>
            </div>
          </div>
          <div className="gov-modal-footer">
            <button type="button" className="btn-gov" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn-gov primary">
              Save Changes
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
