import React from 'react';
import { X, Download } from 'lucide-react';

export function PhotoZoomModal({ zoomedPhoto, onClose }) {
  if (!zoomedPhoto) return null;

  return (
    <div className="gov-modal-backdrop" onClick={onClose}>
      <div
        className="gov-modal-box"
        style={{ maxWidth: '900px', width: '95%' }}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="gov-modal-header">
          <h3 style={{ fontSize: '0.95rem', fontWeight: 700, color: '#0F172A' }}>
            {zoomedPhoto.title}
          </h3>
          <button className="btn-gov-icon" onClick={onClose}>
            <X size={16} />
          </button>
        </div>
        <div className="gov-modal-body" style={{ padding: '0', background: '#0F172A', display: 'flex', justifyContent: 'center' }}>
          <img
            src={zoomedPhoto.url}
            alt={zoomedPhoto.title}
            style={{ maxWidth: '100%', maxHeight: '78vh', objectFit: 'contain' }}
          />
        </div>
        <div className="gov-modal-footer">
          <a href={zoomedPhoto.url} download className="btn-gov">
            <Download size={13} /> Save Photo
          </a>
          <button className="btn-gov primary" onClick={onClose}>
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
