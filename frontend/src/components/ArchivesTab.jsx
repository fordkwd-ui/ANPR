import React from 'react';
import {
  Calendar,
  CalendarDays,
  Search,
  X,
  Download,
  History,
  Bike,
  Truck,
  Car,
  CheckCircle2,
  AlertTriangle,
  FileText,
} from 'lucide-react';
import { HsrpPlate } from './HsrpPlate';
import { Pagination5 } from './Pagination5';
import { formatTransitTime, parseUtcDate } from '@/utils/date';
import { getPhotoUrl } from '@/utils/media';
import { VEHICLE_TYPE_OPTIONS, formatVehicleType, normalizeVehicleType } from '@/utils/vehicle';

const ARCHIVE_PRESETS = [
  { label: 'Today', id: 'today' },
  { label: 'Yesterday', id: 'yesterday' },
  { label: 'Last 7 Days', id: '7d' },
  { label: 'Last 30 Days', id: '30d' },
  { label: 'Month to Date', id: 'mtd' },
  { label: 'Last 365 Days', id: '365d' },
  { label: 'Custom...', id: 'custom' },
];

export function ArchivesTab({
  archiveRangeLabel,
  archivePreset,
  applyArchivePreset,
  onOpenScheduleModal,
  archiveTotals,
  archiveSearchPlate,
  setArchiveSearchPlate,
  archiveVehicleType,
  setArchiveVehicleType,
  archiveStatus,
  setArchiveStatus,
  archivePage,
  setArchivePage,
  archivePageSize,
  totalArchivePages,
  archiveFilteredDetections,
  paginatedArchive,
  onExportArchiveCSV,
  onZoomPhoto,
  onOpenDossier,
}) {
  return (
    <div className="mx-auto max-w-[1440px] px-4 py-6 sm:px-6 space-y-5">
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-bold tracking-tight text-slate-900">
            Passage Archives &amp; Audit History
          </h2>
          <p className="mt-0.5 text-xs text-slate-500">
            Search, filter, and export historical vehicle crossings with plate crops and full vehicle evidence.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700">
            <Calendar size={14} className="text-emerald-700" />
            <span>{archiveRangeLabel}</span>
          </div>
          <button
            type="button"
            onClick={onOpenScheduleModal}
            className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-700 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-800 transition cursor-pointer"
          >
            <CalendarDays size={14} />
            <span>Date Range</span>
          </button>
        </div>
      </section>

      <section className="flex flex-wrap items-center gap-2">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mr-1">
          Range:
        </span>
        {ARCHIVE_PRESETS.map((p) => (
          <button
            key={p.id}
            type="button"
            onClick={() => applyArchivePreset(p.id)}
            className={`rounded-full px-3 py-1 text-xs font-semibold transition cursor-pointer ${
              archivePreset === p.id
                ? 'bg-emerald-700 text-white shadow-xs'
                : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
            }`}
          >
            {p.label}
          </button>
        ))}
      </section>

      <section className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <span className="text-xs font-medium text-slate-500">Passes in Range</span>
          <div className="mt-1 text-2xl font-bold text-slate-900 tabular-nums">{archiveTotals.total}</div>
          <span className="text-[11px] text-slate-400">Matched records</span>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <span className="text-xs font-medium text-slate-500">Trucks &amp; Buses</span>
          <div className="mt-1 text-2xl font-bold text-slate-900 tabular-nums">{archiveTotals.heavyVehicles}</div>
          <span className="text-[11px] text-slate-400">Heavy vehicle classes</span>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <span className="text-xs font-medium text-slate-500">Needs Review</span>
          <div
            className={`mt-1 text-2xl font-bold tabular-nums ${
              archiveTotals.needsReview > 0 ? 'text-amber-600' : 'text-slate-900'
            }`}
          >
            {archiveTotals.needsReview}
          </div>
          <span className="text-[11px] text-slate-400">Manual check flagged</span>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <span className="text-xs font-medium text-slate-500">Stationary at Gate</span>
          <div className="mt-1 text-2xl font-bold text-emerald-700 tabular-nums">{archiveTotals.stoppedPasses}</div>
          <span className="text-[11px] text-slate-400">0.0 km/h stopped reads</span>
        </div>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-3.5 shadow-xs flex flex-wrap items-center justify-between gap-3">
        <div className="relative flex-1 min-w-[220px] max-w-sm">
          <Search
            size={15}
            className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
          />
          <input
            type="text"
            placeholder="Search archived number plate..."
            value={archiveSearchPlate}
            onChange={(e) => {
              setArchiveSearchPlate(e.target.value);
              setArchivePage(1);
            }}
            className="w-full rounded-lg border border-slate-200 bg-slate-50/50 pl-9 pr-8 py-1.5 text-xs font-medium text-slate-900 placeholder:text-slate-400 focus:border-emerald-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-emerald-600/15"
          />
          {archiveSearchPlate && (
            <button
              type="button"
              onClick={() => setArchiveSearchPlate('')}
              className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-0.5 text-slate-400 hover:text-slate-700 cursor-pointer"
            >
              <X size={13} />
            </button>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={archiveVehicleType}
            onChange={(e) => {
              setArchiveVehicleType(e.target.value);
              setArchivePage(1);
            }}
            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 focus:border-emerald-600 focus:outline-none"
          >
            <option value="">All Vehicle Types</option>
            {VEHICLE_TYPE_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>

          <select
            value={archiveStatus}
            onChange={(e) => {
              setArchiveStatus(e.target.value);
              setArchivePage(1);
            }}
            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 focus:border-emerald-600 focus:outline-none"
          >
            <option value="">All Statuses</option>
            <option value="verified">Verified</option>
            <option value="needs_review">Needs Review</option>
            <option value="corrected">Corrected</option>
          </select>

          <button
            type="button"
            onClick={onExportArchiveCSV}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition cursor-pointer"
          >
            <Download size={13} />
            <span>Export CSV</span>
          </button>
        </div>
      </section>

      <main className="rounded-xl border border-slate-200 bg-white shadow-xs overflow-hidden">
        {archiveFilteredDetections.length === 0 ? (
          <div className="px-6 py-16 text-center">
            <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-slate-100 text-slate-400">
              <History size={22} />
            </div>
            <h3 className="text-sm font-semibold text-slate-900">
              No Records Found in Selected Range
            </h3>
            <p className="mt-1 text-xs text-slate-500">
              Adjust your filters or expand the date range to Last 30 Days.
            </p>
            <button
              type="button"
              onClick={() => applyArchivePreset('30d')}
              className="mt-4 inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition cursor-pointer"
            >
              <Calendar size={13} /> Switch to Last 30 Days
            </button>
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50/80 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    <th className="px-4 py-3">Pass #</th>
                    <th className="px-4 py-3">Number Plate &amp; Crop</th>
                    <th className="px-4 py-3">Vehicle Type</th>
                    <th className="px-4 py-3">Capture Date &amp; Time</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Images (Plate / Vehicle)</th>
                    <th className="px-4 py-3 text-right">Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-xs">
                  {paginatedArchive.map((d, idx) => {
                    const plateUrl = getPhotoUrl(d, 'plate');
                    const vehicleUrl = getPhotoUrl(d, 'vehicle');
                    const vNorm = normalizeVehicleType(d.vehicle_type);

                    return (
                      <tr key={d.id || idx} className="hover:bg-slate-50/70 transition">
                        <td className="px-4 py-3 font-mono font-semibold text-slate-600 tabular-nums">
                          <div>#{String(d.day_serial || idx + 1).padStart(3, '0')}</div>
                          {(d.camera_id === 'demo-simulator' || (d.event_id || d.event_uid || '').startsWith('demo-')) && (
                            <span className="mt-1 inline-block rounded bg-amber-100 px-1.5 py-0.5 font-sans text-[9px] font-bold uppercase tracking-wide text-amber-900">
                              Sample Data
                            </span>
                          )}
                        </td>

                        <td className="px-4 py-3">
                          <div className="flex items-center gap-3">
                            {plateUrl ? (
                              <button
                                type="button"
                                onClick={() => onZoomPhoto({ url: plateUrl, title: `Plate Image — Pass #${d.day_serial || d.id}` })}
                                className="h-9 w-20 shrink-0 overflow-hidden rounded-md border border-slate-200 bg-slate-900 cursor-pointer"
                              >
                                <img src={plateUrl} alt="Plate Image" className="h-full w-full object-cover" />
                              </button>
                            ) : (
                              <div className="flex h-9 w-20 shrink-0 items-center justify-center rounded-md border border-dashed border-slate-200 bg-slate-50 text-[10px] text-slate-400">
                                No plate
                              </div>
                            )}

                            <div>
                              <HsrpPlate plate={d.plate} rawPlate={d.plate_raw} isValid={d.plate_valid} />
                              <span className="mt-1 block font-mono text-[11px] font-medium text-emerald-700">
                                {Math.round((d.plate_conf || 0) * 100)}% conf
                              </span>
                            </div>
                          </div>
                        </td>

                        <td className="px-4 py-3">
                          <div className="flex items-center gap-1.5 font-semibold text-slate-900">
                            {vNorm === 'motorcycle' && <Bike size={14} className="text-emerald-700" />}
                            {(vNorm === 'truck' || vNorm === 'bus') && <Truck size={14} className="text-sky-700" />}
                            {['car', 'van', 'auto_rickshaw'].includes(vNorm) && <Car size={14} className="text-slate-500" />}
                            <span>{formatVehicleType(d.vehicle_type)}</span>
                            {d.vehicle_type_confidence != null && (
                              <span className="font-normal text-slate-400 tabular-nums">
                                ({Math.round(d.vehicle_type_confidence * 100)}%)
                              </span>
                            )}
                          </div>
                          <div className="mt-0.5 text-[11px] text-slate-500 capitalize">
                            {d.vehicle_color || 'Color unknown'}
                            {d.camera_id ? ` • ${d.camera_id}` : ''}
                          </div>
                        </td>

                        <td className="px-4 py-3 whitespace-nowrap">
                          <div className="font-semibold text-slate-800 tabular-nums">
                            {formatTransitTime(d.captured_at)}
                          </div>
                          <div className="text-[11px] text-slate-400">
                            {parseUtcDate(d.captured_at).toLocaleDateString('en-IN', {
                              day: 'numeric',
                              month: 'short',
                              year: 'numeric',
                            })}
                          </div>
                        </td>

                        <td className="px-4 py-3">
                          <span
                            className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold capitalize ${
                              d.status === 'verified'
                                ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                                : d.status === 'needs_review'
                                ? 'bg-amber-50 text-amber-700 border border-amber-200'
                                : 'bg-sky-50 text-sky-700 border border-sky-200'
                            }`}
                          >
                            {d.status === 'verified' && <CheckCircle2 size={11} />}
                            {d.status === 'needs_review' && <AlertTriangle size={11} />}
                            {d.status.replace(/_/g, ' ')}
                          </span>
                        </td>

                        <td className="px-4 py-3">
                          <div className="flex items-center gap-2">
                            {plateUrl ? (
                              <button
                                type="button"
                                onClick={() => onZoomPhoto({ url: plateUrl, title: `Plate Image — Pass #${d.day_serial || d.id}` })}
                                className="relative h-11 w-16 overflow-hidden rounded-md border border-slate-200 bg-slate-100 cursor-pointer"
                              >
                                <img src={plateUrl} alt="Plate Image" className="h-full w-full object-cover" />
                                <span className="absolute bottom-0 inset-x-0 bg-slate-900/70 py-0.2 text-center text-[9px] font-semibold text-white">
                                  Plate
                                </span>
                              </button>
                            ) : (
                              <div className="flex h-11 w-16 items-center justify-center rounded-md border border-dashed border-slate-200 bg-slate-50 px-1 text-center text-[9px] text-slate-400">
                                Image unavailable
                              </div>
                            )}

                            {vehicleUrl ? (
                              <button
                                type="button"
                                onClick={() => onZoomPhoto({ url: vehicleUrl, title: `Full Vehicle Image — Pass #${d.day_serial || d.id}` })}
                                className="relative h-11 w-16 overflow-hidden rounded-md border border-slate-200 bg-slate-100 cursor-pointer"
                              >
                                <img src={vehicleUrl} alt="Full Vehicle Image" className="h-full w-full object-cover" />
                                <span className="absolute bottom-0 inset-x-0 bg-slate-900/70 py-0.2 text-center text-[9px] font-semibold text-white">
                                  Vehicle
                                </span>
                              </button>
                            ) : (
                              <div className="flex h-11 w-16 items-center justify-center rounded-md border border-dashed border-slate-200 bg-slate-50 px-1 text-center text-[9px] text-slate-400">
                                Image unavailable
                              </div>
                            )}
                          </div>
                        </td>

                        <td className="px-4 py-3 text-right">
                          <button
                            type="button"
                            onClick={() => onOpenDossier(d)}
                            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-emerald-700 hover:bg-emerald-50 transition cursor-pointer"
                          >
                            <FileText size={12} /> Dossier
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 bg-slate-50/50 px-4 py-3 text-xs text-slate-500">
              <div>
                Showing{' '}
                <strong className="text-slate-800">{(archivePage - 1) * archivePageSize + 1}</strong> to{' '}
                <strong className="text-slate-800">{Math.min(archivePage * archivePageSize, archiveFilteredDetections.length)}</strong>{' '}
                of <strong className="text-slate-800">{archiveFilteredDetections.length}</strong> passes
              </div>
              <Pagination5
                currentPage={archivePage}
                totalPages={totalArchivePages}
                onPageChange={(p) => setArchivePage(p)}
              />
            </div>
          </>
        )}
      </main>
    </div>
  );
}
