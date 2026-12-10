import React from 'react';
import { Camera, X, Upload, Video, RefreshCw, Check } from 'lucide-react';
import { VEHICLE_TYPE_OPTIONS } from '@/utils/vehicle';

export function CaptureModal({
  isOpen,
  onClose,
  canvasRef,
  fileInputRef,
  videoRef,
  cameraStreamActive,
  capturePhotoPreview,
  capturePhotoFile,
  isCapturing,
  capturePlate,
  setCapturePlate,
  captureVehicleType,
  setCaptureVehicleType,
  captureColor,
  setCaptureColor,
  captureLoadType,
  setCaptureLoadType,
  onFileSelect,
  onStartLiveCamera,
  onStopLiveCamera,
  onSnapFromLiveCamera,
  onClearPhoto,
  onSubmit,
}) {
  if (!isOpen) return null;

  return (
    <div className="gov-modal-backdrop" onClick={onClose}>
      <div className="gov-modal-box" style={{ maxWidth: '620px' }} onClick={(e) => e.stopPropagation()}>
        <div className="gov-modal-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Camera size={20} color="var(--forest-green-700)" />
            <div>
              <h3 style={{ fontSize: '0.98rem', fontWeight: 700, color: '#0F172A', margin: 0 }}>
                Mobile Camera Vehicle Capture &amp; ANPR
              </h3>
              <p style={{ fontSize: '0.72rem', color: 'var(--text-muted)', margin: 0 }}>
                Snap a vehicle photo. System runs OCR, extracts crops, and saves all 3 evidence photos.
              </p>
            </div>
          </div>
          <button className="btn-gov-icon" onClick={onClose}>
            <X size={16} />
          </button>
        </div>

        <canvas ref={canvasRef} style={{ display: 'none' }} />
        <input
          ref={fileInputRef}
          type="file"
          accept="image/*"
          capture="environment"
          style={{ display: 'none' }}
          onChange={onFileSelect}
        />

        <form onSubmit={onSubmit}>
          <div className="gov-modal-body" style={{ maxHeight: '70vh', overflowY: 'auto' }}>
            {cameraStreamActive ? (
              <div className="camera-viewfinder-box">
                <video ref={videoRef} autoPlay playsInline muted className="camera-video-elem" />
                <div className="camera-overlay-reticle">
                  <div className="camera-target-box">ALIGN NUMBER PLATE HERE</div>
                </div>
                <div className="camera-shutter-bar">
                  <button
                    type="button"
                    className="camera-shutter-btn"
                    onClick={onSnapFromLiveCamera}
                    title="Take Instant Photo"
                  >
                    <div className="camera-shutter-inner" />
                  </button>
                  <button
                    type="button"
                    className="btn-gov"
                    style={{ background: '#1E293B', color: '#fff', fontSize: '0.75rem' }}
                    onClick={onStopLiveCamera}
                  >
                    Stop Live View
                  </button>
                </div>
              </div>
            ) : capturePhotoPreview ? (
              <div style={{ marginBottom: '1rem', textAlign: 'center' }}>
                <img src={capturePhotoPreview} alt="Captured Vehicle" className="camera-preview-img" />
                <div style={{ marginTop: '0.5rem', display: 'flex', justifyContent: 'center', gap: '0.5rem' }}>
                  <button
                    type="button"
                    className="btn-gov"
                    style={{ fontSize: '0.75rem' }}
                    onClick={() => fileInputRef.current?.click()}
                  >
                    <Camera size={13} /> Retake with Phone Camera
                  </button>
                  <button
                    type="button"
                    className="btn-gov"
                    style={{ fontSize: '0.75rem' }}
                    onClick={onClearPhoto}
                  >
                    Clear
                  </button>
                </div>
              </div>
            ) : (
              <div style={{ marginBottom: '1rem' }}>
                <div className="camera-upload-zone" onClick={() => fileInputRef.current?.click()}>
                  <Camera size={38} color="#047857" />
                  <div style={{ fontWeight: 700, fontSize: '0.92rem', color: '#0F172A' }}>
                    Tap to Snap Photo with Mobile Camera
                  </div>
                  <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>
                    Opens your phone&apos;s camera instantly or choose from gallery
                  </div>
                  <span className="btn-gov" style={{ pointerEvents: 'none', marginTop: '0.25rem', fontSize: '0.76rem' }}>
                    <Upload size={12} /> Select / Capture Photo
                  </span>
                </div>

                <div style={{ textAlign: 'center', margin: '0.5rem 0', color: 'var(--text-muted)', fontSize: '0.72rem' }}>
                  — OR —
                </div>

                <button
                  type="button"
                  className="btn-gov"
                  style={{ width: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.5rem', fontSize: '0.78rem' }}
                  onClick={onStartLiveCamera}
                >
                  <Video size={14} /> Open In-Browser Live Viewfinder
                </button>
              </div>
            )}

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
              <div>
                <label style={{ display: 'block', fontSize: '0.72rem', fontWeight: 600, color: 'var(--text-secondary)', marginBottom: '0.25rem' }}>
                  License Plate (Optional — auto-read by OCR)
                </label>
                <input
                  type="text"
                  className="gov-search-input"
                  placeholder="e.g. CG 07 CU 8073"
                  value={capturePlate}
                  onChange={(e) => setCapturePlate(e.target.value)}
                />
              </div>

              <div>
                <label style={{ display: 'block', fontSize: '0.72rem', fontWeight: 600, color: 'var(--text-secondary)', marginBottom: '0.25rem' }}>
                  Vehicle Type
                </label>
                <select
                  className="gov-search-input"
                  value={captureVehicleType}
                  onChange={(e) => setCaptureVehicleType(e.target.value)}
                >
                  {VEHICLE_TYPE_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label style={{ display: 'block', fontSize: '0.72rem', fontWeight: 600, color: 'var(--text-secondary)', marginBottom: '0.25rem' }}>
                  Vehicle Color
                </label>
                <select
                  className="gov-search-input"
                  value={captureColor}
                  onChange={(e) => setCaptureColor(e.target.value)}
                >
                  <option value="white">White</option>
                  <option value="silver">Silver / Grey</option>
                  <option value="black">Black</option>
                  <option value="red">Red</option>
                  <option value="yellow">Yellow</option>
                  <option value="blue">Blue</option>
                  <option value="brown">Brown</option>
                </select>
              </div>

              <div>
                <label style={{ display: 'block', fontSize: '0.72rem', fontWeight: 600, color: 'var(--text-secondary)', marginBottom: '0.25rem' }}>
                  Cargo Bed Classification
                </label>
                <select
                  className="gov-search-input"
                  value={captureLoadType}
                  onChange={(e) => setCaptureLoadType(e.target.value)}
                >
                  <option value="empty">Empty Bed</option>
                  <option value="timber_logs">Timber / Logs</option>
                  <option value="bamboo">Bamboo</option>
                  <option value="sand">Sand</option>
                  <option value="stone_gravel">Stone / Gravel</option>
                  <option value="bags">Agricultural Bags</option>
                </select>
              </div>
            </div>
          </div>

          <div className="gov-modal-footer">
            <button
              type="button"
              className="btn-gov"
              onClick={onClose}
            >
              Cancel
            </button>
            <button
              type="submit"
              className="btn-gov primary"
              disabled={!capturePhotoFile || isCapturing}
              style={{ minWidth: '170px' }}
            >
              {isCapturing ? (
                <>
                  <RefreshCw size={13} className="spin" />
                  <span>Processing OCR &amp; Saving...</span>
                </>
              ) : (
                <>
                  <Check size={14} />
                  <span>Process &amp; Save Pass</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
