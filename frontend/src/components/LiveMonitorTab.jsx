import React from 'react';
import {
  Activity,
  Car,
  Truck,
  AlertTriangle,
  Search,
  X,
  List,
  LayoutGrid,
  Download,
  Video,
  Trash2,
  Camera,
  Maximize2,
  Clock,
  Bike,
  CheckCircle2,
  FileText,
  Edit3,
} from 'lucide-react';
import { HsrpPlate } from './HsrpPlate';
import { formatTransitTime, formatTimeAgo } from '@/utils/date';
import { getPhotoUrl } from '@/utils/media';
import { VEHICLE_TYPE_OPTIONS, formatVehicleType, normalizeVehicleType } from '@/utils/vehicle';

export function LiveMonitorTab({
  liveStats,
  filteredLiveDetections,
  searchPlate,
  setSearchPlate,
  filterVehicleType,
  setFilterVehicleType,
  filterStatus,
  setFilterStatus,
  viewMode,
  setViewMode,
  currentUser,
  onExportCSV,
  onOpenRecordings,
  onClearRegister,
  onZoomPhoto,
  onOpenDossier,
  onQuickVerify,
  onEditDetection,
}) {
  const hasFilters = Boolean(searchPlate || filterVehicleType || filterStatus);

  return (
    <div className="mx-auto max-w-[1440px] px-4 py-6 sm:px-6 space-y-5">
      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <button
          type="button"
          onClick={() => {
            setFilterStatus('');
            setFilterVehicleType('');
            setSearchPlate('');
          }}
          className={`text-left rounded-xl border bg-white p-4 shadow-xs transition hover:shadow-sm cursor-pointer ${
            !hasFilters ? 'border-emerald-600/40 ring-1 ring-emerald-600/10' : 'border-slate-200'
          }`}
        >
          <div className="flex items-start justify-between">
            <div>
              <p className="text-xs font-medium text-slate-500">Today&apos;s Passages (24h)</p>
              <p className="mt-1.5 text-2xl font-bold text-slate-900 tabular-nums">{liveStats.vehicles}</p>
              <p className="mt-1 inline-flex items-center gap-1 text-[11px] text-slate-500">
                <Activity size={12} className="text-emerald-600" /> Tracked vehicle crossings
              </p>
            </div>
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700">
              <Car size={18} />
            </div>
          </div>
        </button>

        <button
          type="button"
          onClick={() => setFilterVehicleType(filterVehicleType === 'heavy' ? '' : 'heavy')}
          className={`text-left rounded-xl border bg-white p-4 shadow-xs transition hover:shadow-sm cursor-pointer ${
            filterVehicleType === 'heavy' ? 'border-sky-600/40 ring-1 ring-sky-600/10' : 'border-slate-200'
          }`}
        >
          <div className="flex items-start justify-between">
            <div>
              <p className="text-xs font-medium text-slate-500">Trucks &amp; Buses</p>
              <p className="mt-1.5 text-2xl font-bold text-slate-900 tabular-nums">{liveStats.heavyVehicles}</p>
              <p className="mt-1 inline-flex items-center gap-1 text-[11px] text-slate-500">
                <Truck size={12} className="text-sky-600" /> Heavy transport classes
              </p>
            </div>
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-sky-50 text-sky-700">
              <Truck size={18} />
            </div>
          </div>
        </button>

        <button
          type="button"
          onClick={() => setFilterVehicleType(filterVehicleType === 'passenger' ? '' : 'passenger')}
          className={`text-left rounded-xl border bg-white p-4 shadow-xs transition hover:shadow-sm cursor-pointer ${
            filterVehicleType === 'passenger' ? 'border-emerald-600/40 ring-1 ring-emerald-600/10' : 'border-slate-200'
          }`}
        >
          <div className="flex items-start justify-between">
            <div>
              <p className="text-xs font-medium text-slate-500">Cars, Vans &amp; 2-Wheelers</p>
              <p className="mt-1.5 text-2xl font-bold text-slate-900 tabular-nums">{liveStats.passengerVehicles}</p>
              <p className="mt-1 inline-flex items-center gap-1 text-[11px] text-slate-500">
                <Bike size={12} className="text-emerald-600" /> Light &amp; commuter traffic
              </p>
            </div>
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-slate-100 text-slate-700">
              <Bike size={18} />
            </div>
          </div>
        </button>

        <button
          type="button"
          onClick={() => setFilterStatus(filterStatus === 'needs_review' ? '' : 'needs_review')}
          className={`text-left rounded-xl border bg-white p-4 shadow-xs transition hover:shadow-sm cursor-pointer ${
            filterStatus === 'needs_review'
              ? 'border-amber-500/50 ring-1 ring-amber-500/15'
              : 'border-slate-200'
          }`}
        >
          <div className="flex items-start justify-between">
            <div>
              <p className="text-xs font-medium text-slate-500">Needs Review</p>
              <p
                className={`mt-1.5 text-2xl font-bold tabular-nums ${
                  liveStats.needs_review > 0 ? 'text-amber-600' : 'text-slate-900'
                }`}
              >
                {liveStats.needs_review}
              </p>
              <p className="mt-1 inline-flex items-center gap-1 text-[11px] text-slate-500">
                <AlertTriangle size={12} className="text-amber-500" /> Low-confidence OCR check
              </p>
            </div>
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-amber-50 text-amber-600">
              <AlertTriangle size={18} />
            </div>
          </div>
        </button>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-3.5 shadow-xs flex flex-wrap items-center justify-between gap-3">
        <div className="relative flex-1 min-w-[220px] max-w-sm">
          <Search
            size={15}
            className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
          />
          <input
            type="text"
            placeholder="Search number plate (e.g. CG07, MH12)..."
            value={searchPlate}
            onChange={(e) => setSearchPlate(e.target.value)}
            className="w-full rounded-lg border border-slate-200 bg-slate-50/50 pl-9 pr-8 py-1.5 text-xs font-medium text-slate-900 placeholder:text-slate-400 focus:border-emerald-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-emerald-600/15"
          />
          {searchPlate && (
            <button
              type="button"
              title="Clear plate search"
              onClick={() => setSearchPlate('')}
              className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-0.5 text-slate-400 hover:text-slate-700 cursor-pointer"
            >
              <X size={13} />
            </button>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={filterVehicleType}
            onChange={(e) => setFilterVehicleType(e.target.value)}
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
            value={filterStatus}
            onChange={(e) => setFilterStatus(e.target.value)}
            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 focus:border-emerald-600 focus:outline-none"
          >
            <option value="">All Statuses ({liveStats.vehicles})</option>
            <option value="verified">Verified ({Math.max(0, liveStats.vehicles - liveStats.needs_review)})</option>
            <option value="needs_review">Needs Review ({liveStats.needs_review})</option>
            <option value="corrected">Corrected</option>
          </select>

          <div className="inline-flex rounded-lg border border-slate-200 bg-slate-100 p-0.5">
            <button
              type="button"
              onClick={() => setViewMode('table')}
              title="Table View"
              className={`rounded-md p-1.5 transition cursor-pointer ${
                viewMode === 'table' ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-500 hover:text-slate-800'
              }`}
            >
              <List size={14} />
            </button>
            <button
              type="button"
              onClick={() => setViewMode('cards')}
              title="Cards View"
              className={`rounded-md p-1.5 transition cursor-pointer ${
                viewMode === 'cards' ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-500 hover:text-slate-800'
              }`}
            >
              <LayoutGrid size={14} />
            </button>
          </div>

          {currentUser && (currentUser.role === 'reviewer' || currentUser.role === 'admin') && (
            <button
              type="button"
              onClick={onExportCSV}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition cursor-pointer"
            >
              <Download size={13} />
              <span>Export CSV</span>
            </button>
          )}

          <button
            type="button"
            onClick={onOpenRecordings}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition cursor-pointer"
          >
            <Video size={13} className="text-slate-500" />
            <span>Recordings</span>
          </button>

          {currentUser?.role === 'admin' && filteredLiveDetections.length > 0 && (
            <button
              type="button"
              onClick={onClearRegister}
              title="Clear all register entries"
              className="inline-flex items-center gap-1 rounded-lg border border-red-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-red-600 hover:bg-red-50 transition cursor-pointer"
            >
              <Trash2 size={13} />
              <span>Clear</span>
            </button>
          )}
        </div>
      </section>

      {hasFilters && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-semibold text-slate-500">Active Filters:</span>
            {searchPlate && (
              <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-0.5 font-medium text-slate-700">
                Plate: <strong>{searchPlate}</strong>
                <button type="button" onClick={() => setSearchPlate('')} className="hover:text-slate-900 cursor-pointer">
                  <X size={12} />
                </button>
              </span>
            )}
            {filterVehicleType && (
              <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-0.5 font-medium text-slate-700">
                Vehicle Type:{' '}
                <strong>
                  {filterVehicleType === 'heavy'
                    ? 'Trucks & Buses'
                    : filterVehicleType === 'passenger'
                    ? 'Cars, Vans & 2-Wheelers'
                    : formatVehicleType(filterVehicleType)}
                </strong>
                <button type="button" onClick={() => setFilterVehicleType('')} className="hover:text-slate-900 cursor-pointer">
                  <X size={12} />
                </button>
              </span>
            )}
            {filterStatus && (
              <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-0.5 font-medium text-slate-700">
                Status: <strong className="capitalize">{filterStatus.replace(/_/g, ' ')}</strong>
                <button type="button" onClick={() => setFilterStatus('')} className="hover:text-slate-900 cursor-pointer">
                  <X size={12} />
                </button>
              </span>
            )}
          </div>
          <button
            type="button"
            onClick={() => {
              setSearchPlate('');
              setFilterVehicleType('');
              setFilterStatus('');
            }}
            className="text-xs font-semibold text-emerald-700 hover:underline cursor-pointer"
          >
            Reset filters
          </button>
        </div>
      )}

      <main className="rounded-xl border border-slate-200 bg-white shadow-xs overflow-hidden">
        {filteredLiveDetections.length === 0 ? (
          <div className="px-6 py-16 text-center">
            <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-slate-100 text-slate-400">
              <Camera size={22} />
            </div>
            {hasFilters ? (
              <>
                <h3 className="text-sm font-semibold text-slate-900">
                  No 24-Hour Passages Match Active Filters
                </h3>
                <p className="mt-1 text-xs text-slate-500">
                  Clear search or vehicle type filters to view all recent crossings.
                </p>
              </>
            ) : (
              <>
                <h3 className="text-sm font-semibold text-slate-900">
                  No Gate Passages Recorded in the Last 24 Hours
                </h3>
                <p className="mt-1 mx-auto max-w-md text-xs text-slate-500">
                  Vehicles detected from the live RTSP camera feed or uploaded via Snap Photo appear here automatically with plate crop, full vehicle image, and type.
                </p>
              </>
            )}
          </div>
        ) : viewMode === 'table' ? (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50/80 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  <th className="px-4 py-3">Pass #</th>
                  <th className="px-4 py-3">Number Plate &amp; Crop</th>
                  <th className="px-4 py-3">Vehicle Type</th>
                  <th className="px-4 py-3">Capture Time</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Images (Plate / Vehicle)</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-xs">
                {filteredLiveDetections.map((d, idx) => {
                  const plateUrl = getPhotoUrl(d, 'plate');
                  const vehicleUrl = getPhotoUrl(d, 'vehicle');
                  const vNorm = normalizeVehicleType(d.vehicle_type);

                  return (
                    <tr
                      key={`${d.id || idx}-${idx}`}
                      className={`hover:bg-slate-50/70 transition ${d.isNew ? 'bg-emerald-50/30' : ''}`}
                    >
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
                              title="Click to enlarge Plate Image"
                              className="group relative h-9 w-20 shrink-0 overflow-hidden rounded-md border border-slate-200 bg-slate-900 cursor-pointer"
                            >
                              <img src={plateUrl} alt="Plate Image" className="h-full w-full object-cover" />
                              <span className="absolute inset-0 flex items-center justify-center bg-slate-900/0 text-white opacity-0 group-hover:bg-slate-900/35 group-hover:opacity-100 transition">
                                <Maximize2 size={12} />
                              </span>
                            </button>
                          ) : (
                            <div className="flex h-9 w-20 shrink-0 items-center justify-center rounded-md border border-dashed border-slate-200 bg-slate-50 text-[10px] text-slate-400">
                              No plate
                            </div>
                          )}

                          <div>
                            <HsrpPlate plate={d.plate} rawPlate={d.plate_raw} isValid={d.plate_valid} />
                            <div className="mt-1 flex items-center gap-2 text-[11px] text-slate-500">
                              <span className="font-mono font-medium text-emerald-700">
                                {Math.round((d.plate_conf || 0) * 100)}% conf
                              </span>
                              <button
                                type="button"
                                onClick={() => setSearchPlate(d.plate || d.plate_raw)}
                                className="inline-flex items-center gap-0.5 text-slate-500 hover:text-slate-800 cursor-pointer"
                              >
                                <Clock size={10} /> History
                              </button>
                            </div>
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
                          {formatTimeAgo(d.captured_at)}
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
                              title="Plate Image — Click to enlarge"
                              className="group relative h-11 w-16 overflow-hidden rounded-md border border-slate-200 bg-slate-100 cursor-pointer"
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
                              title="Full Vehicle Image — Click to enlarge"
                              className="group relative h-11 w-16 overflow-hidden rounded-md border border-slate-200 bg-slate-100 cursor-pointer"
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
                        <div className="inline-flex items-center gap-1">
                          <button
                            type="button"
                            onClick={() => onOpenDossier(d)}
                            title="Open Event Details"
                            className="inline-flex h-7 w-7 items-center justify-center rounded-md border border-slate-200 bg-white text-emerald-700 hover:bg-emerald-50 transition cursor-pointer"
                          >
                            <FileText size={13} />
                          </button>
                          {d.status !== 'verified' && (
                            <button
                              type="button"
                              onClick={() => onQuickVerify(d.id)}
                              title="Verify Passage"
                              className="inline-flex h-7 w-7 items-center justify-center rounded-md border border-slate-200 bg-white text-emerald-700 hover:bg-emerald-50 transition cursor-pointer"
                            >
                              <CheckCircle2 size={13} />
                            </button>
                          )}
                          {currentUser && (currentUser.role === 'reviewer' || currentUser.role === 'admin') && (
                            <button
                              type="button"
                              onClick={() => onEditDetection(d)}
                              title="Correct Passage"
                              className="inline-flex h-7 w-7 items-center justify-center rounded-md border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 transition cursor-pointer"
                            >
                              <Edit3 size={13} />
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4 p-4 sm:grid-cols-2 lg:grid-cols-3">
            {filteredLiveDetections.map((d, idx) => {
              const plateUrl = getPhotoUrl(d, 'plate');
              const vehicleUrl = getPhotoUrl(d, 'vehicle');
              return (
                <article
                  key={`${d.id || idx}-${idx}`}
                  className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs transition hover:shadow-sm"
                >
                  <div className="relative h-44 bg-slate-100">
                    {vehicleUrl ? (
                      <img
                        src={vehicleUrl}
                        alt="Full Vehicle Image"
                        onClick={() => onZoomPhoto({ url: vehicleUrl, title: `Full Vehicle Image — Pass #${d.day_serial || d.id}` })}
                        className="h-full w-full object-cover cursor-pointer"
                      />
                    ) : (
                      <div className="flex h-full flex-col items-center justify-center gap-1 text-xs text-slate-400">
                        <Camera size={22} />
                        <span>Image unavailable</span>
                      </div>
                    )}
                    <span className="absolute top-2.5 left-2.5 rounded-md bg-slate-900/80 px-2 py-0.5 font-mono text-[11px] font-bold text-white">
                      #{String(d.day_serial || idx + 1).padStart(3, '0')}
                    </span>
                  </div>

                  <div className="p-4 space-y-3">
                    <div className="flex items-center justify-between gap-2">
                      <HsrpPlate plate={d.plate} rawPlate={d.plate_raw} isValid={d.plate_valid} />
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] font-semibold capitalize ${
                          d.status === 'verified'
                            ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                            : 'bg-amber-50 text-amber-700 border border-amber-200'
                        }`}
                      >
                        {d.status.replace(/_/g, ' ')}
                      </span>
                    </div>

                    <div className="grid grid-cols-2 gap-2 rounded-lg bg-slate-50 p-2.5 text-xs">
                      <div>
                        <span className="block text-[10px] uppercase text-slate-400">Vehicle Type</span>
                        <span className="font-semibold text-slate-800">{formatVehicleType(d.vehicle_type)}</span>
                      </div>
                      <div>
                        <span className="block text-[10px] uppercase text-slate-400">Captured</span>
                        <span className="font-semibold text-slate-800">{formatTransitTime(d.captured_at)}</span>
                      </div>
                    </div>

                    <div className="flex items-center justify-between gap-2 pt-1">
                      {plateUrl ? (
                        <button
                          type="button"
                          onClick={() => onZoomPhoto({ url: plateUrl, title: `Plate Image — Pass #${d.day_serial || d.id}` })}
                          className="h-9 w-20 overflow-hidden rounded border border-slate-200 cursor-pointer"
                          title="Plate Image"
                        >
                          <img src={plateUrl} alt="Plate Image" className="h-full w-full object-cover" />
                        </button>
                      ) : (
                        <span className="text-[11px] text-slate-400">Plate unavailable</span>
                      )}

                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => onOpenDossier(d)}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer"
                        >
                          <FileText size={12} /> Details
                        </button>
                        {d.status !== 'verified' && (
                          <button
                            type="button"
                            onClick={() => onQuickVerify(d.id)}
                            className="inline-flex items-center gap-1 rounded-lg bg-emerald-700 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-800 cursor-pointer"
                          >
                            <CheckCircle2 size={12} /> Verify
                          </button>
                        )}
                      </div>
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </main>
    </div>
  );
}
