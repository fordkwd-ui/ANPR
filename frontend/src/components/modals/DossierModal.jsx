import React from 'react';
import { Download, X, CheckCircle2, Maximize2, ImageOff } from 'lucide-react';
import { HsrpPlate } from '../HsrpPlate';
import { formatTransitTime, formatTimeAgo } from '@/utils/date';
import { getPhotoUrl } from '@/utils/media';
import { formatVehicleType } from '@/utils/vehicle';

export function DossierModal({
  detection,
  onClose,
  onDownloadPhotos,
  onZoomPhoto,
  onQuickVerify,
}) {
  if (!detection) return null;

  const plateUrl = getPhotoUrl(detection, 'plate');
  const vehicleUrl = getPhotoUrl(detection, 'vehicle');
  const cargoUrl = getPhotoUrl(detection, 'load_thumb');

  return (
    <div className="gov-modal-backdrop" onClick={onClose}>
      <div
        className="w-full max-w-4xl overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-slate-50/70 px-6 py-4">
          <div className="flex flex-wrap items-center gap-3">
            <span className="rounded-md bg-slate-900 px-2.5 py-1 font-mono text-xs font-bold text-white">
              PASS #{String(detection.day_serial || detection.id).padStart(3, '0')}
            </span>
            {(detection.camera_id === 'demo-simulator' || (detection.event_id || detection.event_uid || '').startsWith('demo-')) && (
              <span className="rounded-full border border-amber-300 bg-amber-100 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wide text-amber-900">
                Sample Data
              </span>
            )}
            <HsrpPlate
              plate={detection.plate}
              rawPlate={detection.plate_raw}
              isValid={detection.plate_valid}
            />
            <span
              className={`rounded-full px-2.5 py-0.5 text-xs font-semibold capitalize ${
                detection.status === 'verified'
                  ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                  : detection.status === 'needs_review'
                  ? 'bg-amber-50 text-amber-700 border border-amber-200'
                  : 'bg-sky-50 text-sky-700 border border-sky-200'
              }`}
            >
              {detection.status.replace(/_/g, ' ')}
            </span>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => onDownloadPhotos(detection)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition cursor-pointer"
            >
              <Download size={13} />
              <span>Download Photos</span>
            </button>
            <button
              type="button"
              onClick={onClose}
              title="Close details"
              className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-500 hover:bg-slate-50 transition cursor-pointer"
            >
              <X size={15} />
            </button>
          </div>
        </div>

        <div className="max-h-[75vh] overflow-y-auto p-6 space-y-5">
          <div className={`grid grid-cols-1 gap-4 ${cargoUrl ? 'md:grid-cols-3' : 'md:grid-cols-2'}`}>
            <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
              <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50 px-3.5 py-2.5 text-xs">
                <span className="font-semibold text-slate-800">Plate Image</span>
                <span className="font-mono font-semibold text-emerald-700">
                  {Math.round((detection.plate_conf || 0) * 100)}% conf
                </span>
              </div>
              <div
                onClick={() => {
                  if (plateUrl) onZoomPhoto({ url: plateUrl, title: `Plate Image — Pass #${detection.day_serial}` });
                }}
                className={`group relative flex h-52 items-center justify-center bg-slate-950 ${
                  plateUrl ? 'cursor-pointer' : ''
                }`}
              >
                {plateUrl ? (
                  <>
                    <img src={plateUrl} alt="Plate Image" className="h-full w-full object-contain" />
                    <span className="absolute bottom-2 right-2 inline-flex items-center gap-1 rounded-md bg-slate-900/80 px-2 py-1 text-[10px] font-medium text-white opacity-0 group-hover:opacity-100 transition">
                      <Maximize2 size={10} /> Enlarge
                    </span>
                  </>
                ) : (
                  <div className="flex flex-col items-center gap-1.5 text-xs text-slate-400">
                    <ImageOff size={20} />
                    <span>Image unavailable</span>
                  </div>
                )}
              </div>
              <div className="border-t border-slate-100 px-3.5 py-2 text-xs text-slate-600">
                <strong className="text-slate-800">OCR Read:</strong>{' '}
                <span className="font-mono">{detection.plate || detection.plate_raw || 'Unknown'}</span>
              </div>
            </div>

            <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
              <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50 px-3.5 py-2.5 text-xs">
                <span className="font-semibold text-slate-800">Full Vehicle Image</span>
                <span className="font-semibold text-slate-600">
                  {formatVehicleType(detection.vehicle_type)}
                </span>
              </div>
              <div
                onClick={() => {
                  if (vehicleUrl) onZoomPhoto({ url: vehicleUrl, title: `Full Vehicle Image — Pass #${detection.day_serial}` });
                }}
                className={`group relative flex h-52 items-center justify-center bg-slate-950 ${
                  vehicleUrl ? 'cursor-pointer' : ''
                }`}
              >
                {vehicleUrl ? (
                  <>
                    <img src={vehicleUrl} alt="Full Vehicle Image" className="h-full w-full object-contain" />
                    <span className="absolute bottom-2 right-2 inline-flex items-center gap-1 rounded-md bg-slate-900/80 px-2 py-1 text-[10px] font-medium text-white opacity-0 group-hover:opacity-100 transition">
                      <Maximize2 size={10} /> Enlarge
                    </span>
                  </>
                ) : (
                  <div className="flex flex-col items-center gap-1.5 text-xs text-slate-400">
                    <ImageOff size={20} />
                    <span>Image unavailable</span>
                  </div>
                )}
              </div>
              <div className="border-t border-slate-100 px-3.5 py-2 text-xs text-slate-600">
                <strong className="text-slate-800">Vehicle Type:</strong>{' '}
                {formatVehicleType(detection.vehicle_type)}
                {detection.vehicle_type_confidence != null
                  ? ` (${Math.round(detection.vehicle_type_confidence * 100)}%)`
                  : ''}
              </div>
            </div>

            {cargoUrl && (
              <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
                <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50 px-3.5 py-2.5 text-xs">
                  <span className="font-semibold text-slate-800">Additional View</span>
                  <span className="capitalize text-slate-500">
                    {detection.load_type ? detection.load_type.replace(/_/g, ' ') : 'N/A'}
                  </span>
                </div>
                <div
                  onClick={() => onZoomPhoto({ url: cargoUrl, title: `Additional View — Pass #${detection.day_serial}` })}
                  className="group relative flex h-52 items-center justify-center bg-slate-950 cursor-pointer"
                >
                  <img src={cargoUrl} alt="Additional View" className="h-full w-full object-contain" />
                  <span className="absolute bottom-2 right-2 inline-flex items-center gap-1 rounded-md bg-slate-900/80 px-2 py-1 text-[10px] font-medium text-white opacity-0 group-hover:opacity-100 transition">
                    <Maximize2 size={10} /> Enlarge
                  </span>
                </div>
                <div className="border-t border-slate-100 px-3.5 py-2 text-xs text-slate-600">
                  <strong className="text-slate-800">Category:</strong>{' '}
                  {detection.load_type ? detection.load_type.replace(/_/g, ' ') : 'N/A'}
                </div>
              </div>
            )}
          </div>

          <div className="overflow-hidden rounded-xl border border-slate-200 bg-slate-50/70">
            <dl className="grid grid-cols-1 divide-y divide-slate-200/80 sm:grid-cols-2 sm:divide-y-0 sm:gap-px sm:bg-slate-200">
              <div className="bg-white px-4 py-3">
                <dt className="text-[11px] font-medium text-slate-400">Event ID</dt>
                <dd className="mt-0.5 font-mono text-xs text-slate-800">
                  {detection.event_id || detection.event_uid || detection.id}
                </dd>
              </div>
              <div className="bg-white px-4 py-3">
                <dt className="text-[11px] font-medium text-slate-400">Camera Source</dt>
                <dd className="mt-0.5 font-mono text-xs text-slate-800">
                  {detection.camera_id || 'cam-a-anpr'}
                </dd>
              </div>
              <div className="bg-white px-4 py-3">
                <dt className="text-[11px] font-medium text-slate-400">Vehicle Type</dt>
                <dd className="mt-0.5 text-xs font-semibold text-slate-800">
                  {formatVehicleType(detection.vehicle_type)}
                  {detection.vehicle_type_confidence != null
                    ? ` (${Math.round(detection.vehicle_type_confidence * 100)}% conf)`
                    : ''}
                  {detection.vehicle_color ? ` • ${detection.vehicle_color}` : ''}
                </dd>
              </div>
              <div className="bg-white px-4 py-3">
                <dt className="text-[11px] font-medium text-slate-400">Capture Time (IST)</dt>
                <dd className="mt-0.5 text-xs text-slate-800 tabular-nums">
                  {formatTransitTime(detection.captured_at)} ({formatTimeAgo(detection.captured_at)})
                </dd>
              </div>
              <div className="bg-white px-4 py-3">
                <dt className="text-[11px] font-medium text-slate-400">Motion / Direction</dt>
                <dd className="mt-0.5 text-xs text-slate-800">
                  {detection.speed_kph === 0 || detection.speed_kph == null
                    ? '0.0 km/h (Stationary at Gate)'
                    : `${detection.speed_kph} km/h (${detection.direction || 'Gate Crossing'})`}
                </dd>
              </div>
              <div className="bg-white px-4 py-3">
                <dt className="text-[11px] font-medium text-slate-400">Clearance Status</dt>
                <dd className="mt-0.5 text-xs font-semibold capitalize text-slate-800">
                  {detection.status.replace(/_/g, ' ')}
                </dd>
              </div>
            </dl>
          </div>
        </div>

        <div className="flex items-center justify-end gap-2 border-t border-slate-200 bg-slate-50/70 px-6 py-3.5">
          {detection.status !== 'verified' && (
            <button
              type="button"
              onClick={() => onQuickVerify(detection.id)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-700 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-800 transition cursor-pointer"
            >
              <CheckCircle2 size={14} /> Verify Passage
            </button>
          )}
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition cursor-pointer"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
