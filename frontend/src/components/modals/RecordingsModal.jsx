import React from 'react';
import { Video, X, RefreshCw } from 'lucide-react';
import { API_BASE } from '@/utils/media';

export function RecordingsModal({
  isOpen,
  onClose,
  recordingsList,
  recordingsLoading,
  recordingsTotalMb,
  activeVideoUrl,
  setActiveVideoUrl,
  onRefresh,
}) {
  if (!isOpen) return null;

  return (
    <div className="gov-modal-backdrop" onClick={onClose}>
      <div
        className="gov-modal-box"
        style={{ maxWidth: '800px', width: '92%' }}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="gov-modal-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
            <Video size={18} color="#DC2626" />
            <h3 style={{ fontSize: '1rem', fontWeight: 700, color: '#0F172A' }}>
              24/7 Continuous CCTV Video Archive
            </h3>
          </div>
          <button className="btn-gov-icon" onClick={onClose}>
            <X size={16} />
          </button>
        </div>

        <div className="gov-modal-body" style={{ maxHeight: '75vh', overflowY: 'auto' }}>
          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              background: '#F8FAFC',
              padding: '0.75rem 1rem',
              borderRadius: 'var(--radius-sm)',
              border: '1px solid var(--gov-border-subtle)',
            }}
          >
            <div>
              <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                Storage Repository
              </div>
              <div style={{ fontSize: '0.85rem', fontWeight: 700, color: 'var(--forest-green-700)', fontFamily: 'var(--font-mono)' }}>
                ./recordings/ (Local HDD / Edge SSD)
              </div>
            </div>
            <div style={{ textAlign: 'right' }}>
              <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>Archived Space</div>
              <div style={{ fontSize: '0.9rem', fontWeight: 800, color: '#0F172A' }}>
                {recordingsTotalMb} MB ({recordingsList.length} files)
              </div>
            </div>
          </div>

          {activeVideoUrl && (
            <div style={{ marginTop: '1rem', background: '#000', borderRadius: '8px', overflow: 'hidden' }}>
              <div style={{ padding: '0.5rem 0.75rem', background: '#0F172A', color: '#FFF', fontSize: '0.75rem', display: 'flex', justifyContent: 'space-between' }}>
                <span>Continuous Video Playback</span>
                <button style={{ background: 'none', border: 'none', color: '#94A3B8', cursor: 'pointer' }} onClick={() => setActiveVideoUrl(null)}>
                  Close Player
                </button>
              </div>
              <video src={activeVideoUrl} controls autoPlay style={{ width: '100%', maxHeight: '360px', display: 'block' }} />
            </div>
          )}

          <div style={{ marginTop: '1rem' }}>
            {recordingsLoading ? (
              <div style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)' }}>
                <RefreshCw size={20} /> Loading video segments...
              </div>
            ) : recordingsList.length === 0 ? (
              <div style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)' }}>
                No continuous recording files found in ./recordings yet.
              </div>
            ) : (
              <div className="cctv-recordings-grid">
                {recordingsList.map((rec, idx) => (
                  <div
                    key={idx}
                    className={`cctv-recordings-card ${activeVideoUrl && activeVideoUrl.includes(rec.filename) ? 'active' : ''}`}
                    onClick={() => setActiveVideoUrl(`${API_BASE}${rec.stream_url}`)}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                      <Video size={14} color="#DC2626" />
                      <span style={{ fontSize: '0.8rem', fontWeight: 700, fontFamily: 'var(--font-mono)', color: '#0F172A' }}>
                        {rec.filename}
                      </span>
                    </div>
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>
                      {rec.date} • {rec.camera} • {rec.size_mb} MB
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        <div className="gov-modal-footer">
          <button className="btn-gov" onClick={onRefresh}>
            <RefreshCw size={13} /> Refresh List
          </button>
          <button className="btn-gov primary" onClick={onClose}>
            Done
          </button>
        </div>
      </div>
    </div>
  );
}
