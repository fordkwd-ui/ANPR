import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { ChevronLeft, ChevronRight, Check, ChevronDown, Calendar as CalendarIcon } from 'lucide-react';
import { cn } from '@/lib/utils';
import { DATE_PRESETS, computeDateRange } from '@/utils/date';

const DAYS = ['Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su'];

export const ScheduleDate = ({
  onApply,
  onCancel,
  initialRange,
}) => {
  const [selectedPreset, setSelectedPreset] = useState('7d');
  const [viewDate, setViewDate] = useState(() => {
    const now = new Date();
    return new Date(now.getFullYear(), now.getMonth(), 1);
  });
  const [range, setRange] = useState(() => {
    if (initialRange) return initialRange;
    const now = new Date();
    return {
      start: new Date(now.getTime() - 7 * 86400000),
      end: now,
    };
  });

  const applyPreset = (presetId) => {
    setSelectedPreset(presetId);
    const nextRange = computeDateRange(presetId);
    if (!nextRange) return;
    setRange(nextRange);
    setViewDate(new Date(nextRange.start.getFullYear(), nextRange.start.getMonth(), 1));
  };

  const handleDateClick = (date) => {
    if (!range.start || (range.start && range.end)) {
      setRange({ start: date, end: null });
      setSelectedPreset('custom');
    } else if (date < range.start) {
      setRange({ start: date, end: range.start });
    } else {
      setRange({ ...range, end: date });
    }
  };

  const renderMonthGrid = (
    monthDate,
    showLeftNav = false,
    showRightNav = false,
  ) => {
    const year = monthDate.getFullYear();
    const month = monthDate.getMonth();
    const firstDay = (new Date(year, month, 1).getDay() + 6) % 7;
    const daysInMonth = new Date(year, month + 1, 0).getDate();
    const monthName = monthDate.toLocaleString('default', {
      month: 'long',
      year: 'numeric',
    });

    return (
      <div className="schedule-month-col">
        <div className="schedule-month-header">
          {showLeftNav ? (
            <button
              type="button"
              title="Previous Month"
              onClick={() => setViewDate(new Date(year, month - 1, 1))}
              className="schedule-nav-btn"
            >
              <ChevronLeft size={16} strokeWidth={2.5} />
            </button>
          ) : (
            <div className="schedule-nav-placeholder" />
          )}
          <span className="schedule-month-title">
            {monthName}
          </span>
          {showRightNav ? (
            <button
              type="button"
              title="Next Month"
              onClick={() => setViewDate(new Date(year, month + 1, 1))}
              className="schedule-nav-btn"
            >
              <ChevronRight size={16} strokeWidth={2.5} />
            </button>
          ) : (
            <div className="schedule-nav-placeholder" />
          )}
        </div>

        <div className="schedule-days-grid">
          {DAYS.map((d) => (
            <span key={d} className="schedule-day-label">
              {d}
            </span>
          ))}
          {Array.from({ length: firstDay }).map((_, i) => (
            <div key={`empty-${i}`} className="schedule-day-empty" />
          ))}
          {Array.from({ length: daysInMonth }).map((_, i) => {
            const day = i + 1;
            const currentDayDate = new Date(year, month, day);
            const isStart =
              range.start && range.start.toDateString() === currentDayDate.toDateString();
            const isEnd =
              range.end && range.end.toDateString() === currentDayDate.toDateString();
            const isInRange =
              range.start &&
              range.end &&
              currentDayDate > range.start &&
              currentDayDate < range.end;

            return (
              <div
                key={day}
                onClick={() => handleDateClick(currentDayDate)}
                className="schedule-day-cell group"
              >
                {(isInRange || isStart || isEnd) && (
                  <div
                    className={cn(
                      'schedule-range-highlight',
                      isStart && 'is-start',
                      isEnd && 'is-end',
                      isInRange && !isStart && !isEnd && 'is-in-range'
                    )}
                  />
                )}
                {isStart || isEnd ? (
                  <div className="schedule-day-selected">
                    <span className="schedule-day-num active">{day}</span>
                    <motion.div
                      layoutId="activeThumb"
                      className="schedule-day-dot"
                    />
                  </div>
                ) : (
                  <span
                    className={cn(
                      'schedule-day-num',
                      isInRange ? 'in-range' : 'normal'
                    )}
                  >
                    {day}
                  </span>
                )}
              </div>
            );
          })}
        </div>
      </div>
    );
  };

  return (
    <div className="schedule-date-modal-card">
      <div className="schedule-date-body">
        <aside className="schedule-sidebar">
          <div className="schedule-sidebar-title">
            <CalendarIcon size={14} className="text-forest-600" /> Date Presets
          </div>
          {DATE_PRESETS.map((preset, idx) => (
            <React.Fragment key={preset.id}>
              {[2, 5, 8].includes(idx) && (
                <div className="schedule-sidebar-divider" />
              )}
              <button
                type="button"
                onClick={() => applyPreset(preset.id)}
                className={cn(
                  'schedule-preset-btn',
                  selectedPreset === preset.id && 'is-active'
                )}
              >
                <span>{preset.label}</span>
                {selectedPreset === preset.id && (
                  <motion.div
                    initial={{ scale: 0 }}
                    animate={{ scale: 1 }}
                    className="preset-check"
                  >
                    <Check size={12} strokeWidth={3} />
                  </motion.div>
                )}
              </button>
            </React.Fragment>
          ))}
        </aside>

        <main className="schedule-main-content">
          <div className="schedule-inputs-row">
            <DateInput label="Audit Start Date" date={range.start} />
            <DateInput label="Audit End Date" date={range.end} />
          </div>

          <div className="schedule-calendars-row">
            <div className="schedule-calendar-pane">
              {renderMonthGrid(viewDate, true, false)}
            </div>

            <div className="schedule-month-divider" />

            <div className="schedule-calendar-pane">
              {renderMonthGrid(
                new Date(viewDate.getFullYear(), viewDate.getMonth() + 1, 1),
                false,
                true
              )}
            </div>
          </div>
        </main>
      </div>

      <footer className="schedule-footer">
        <div className="schedule-footer-hint">
          {range.start && range.end ? (
            <span>
              Showing transit logs from <strong>{range.start.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })}</strong> to <strong>{range.end.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })}</strong>
            </span>
          ) : (
            <span>Select start and end dates from calendar</span>
          )}
        </div>
        <div className="schedule-footer-btns">
          <button
            type="button"
            onClick={onCancel}
            className="schedule-btn-cancel"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={() => onApply?.(range)}
            className="schedule-btn-apply"
          >
            Apply Date Range
          </button>
        </div>
      </footer>
    </div>
  );
};

const DateInput = ({ label, date }) => (
  <div className="schedule-input-group">
    <label className="schedule-input-label">{label}</label>
    <div className="schedule-input-box">
      <span>
        {date
          ? date.toLocaleDateString('en-IN', {
              day: 'numeric',
              month: 'short',
              year: 'numeric',
            })
          : 'Select Date'}
      </span>
      <ChevronDown size={14} className="text-slate-400" />
    </div>
  </div>
);

export default ScheduleDate;
