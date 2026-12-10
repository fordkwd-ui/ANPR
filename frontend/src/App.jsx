import React, { useState, useEffect, useRef, useCallback } from 'react';
import { Check } from 'lucide-react';
import { ScheduleDate } from './components/ScheduleDate';
import { LoginPortal } from './components/LoginPortal';
import { HeaderBar } from './components/HeaderBar';
import { LiveMonitorTab } from './components/LiveMonitorTab';
import { ArchivesTab } from './components/ArchivesTab';
import { DossierModal } from './components/modals/DossierModal';
import { CorrectionModal } from './components/modals/CorrectionModal';
import { CaptureModal } from './components/modals/CaptureModal';
import { UsersModal } from './components/modals/UsersModal';
import { RecordingsModal } from './components/modals/RecordingsModal';
import { PhotoZoomModal } from './components/modals/PhotoZoomModal';
import { computeDateRange, formatTransitTime, parseUtcDate } from './utils/date';
import { API_BASE, WS_BASE, downloadEvidencePhotos } from './utils/media';
import { formatVehicleType, normalizeVehicleType } from './utils/vehicle';

export default function App() {
  const [token, setToken] = useState(localStorage.getItem('gate_token') || '');
  const [currentUser, setCurrentUser] = useState(() =>
    JSON.parse(localStorage.getItem('gate_user') || 'null')
  );
  const [loginForm, setLoginForm] = useState({ username: '', password: '' });
  const [loginError, setLoginError] = useState('');
  const [loginLoading, setLoginLoading] = useState(false);

  const [showUsersModal, setShowUsersModal] = useState(false);
  const [usersList, setUsersList] = useState([]);
  const [newUserForm, setNewUserForm] = useState({ username: '', password: '', role: 'reviewer' });
  const [userFormError, setUserFormError] = useState('');

  const [showCaptureModal, setShowCaptureModal] = useState(false);
  const [capturePhotoFile, setCapturePhotoFile] = useState(null);
  const [capturePhotoPreview, setCapturePhotoPreview] = useState(null);
  const [captureCargoFile, setCaptureCargoFile] = useState(null);
  const [capturePlate, setCapturePlate] = useState('');
  const [captureVehicleType, setCaptureVehicleType] = useState('car');
  const [captureLoadType, setCaptureLoadType] = useState('empty');
  const [captureColor, setCaptureColor] = useState('white');
  const [isCapturing, setIsCapturing] = useState(false);
  const [cameraStreamActive, setCameraStreamActive] = useState(false);
  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const fileInputRef = useRef(null);

  const [activeTab, setActiveTab] = useState('live_24h');
  const [detections, setDetections] = useState([]);
  const [nowMs, setNowMs] = useState(() => Date.now());
  const [health, setHealth] = useState({ online: false, camera_a_ok: false, camera_b_ok: false, disk_used_pct: 0 });
  const [latency, setLatency] = useState(null);
  const [wsConnected, setWsConnected] = useState(false);

  const [viewMode, setViewMode] = useState('table');
  const [audioEnabled, setAudioEnabled] = useState(true);
  const [toastMessage, setToastMessage] = useState('');
  const [demoMode, setDemoMode] = useState(false);
  const [isSimulating, setIsSimulating] = useState(false);

  const [searchPlate, setSearchPlate] = useState('');
  const [filterVehicleType, setFilterVehicleType] = useState('');
  const [filterStatus, setFilterStatus] = useState('');

  const [archivePreset, setArchivePreset] = useState('7d');
  const [archiveRange, setArchiveRange] = useState(() => computeDateRange('7d'));
  const [showScheduleModal, setShowScheduleModal] = useState(false);
  const [archivePage, setArchivePage] = useState(1);
  const archivePageSize = 10;
  const [archiveSearchPlate, setArchiveSearchPlate] = useState('');
  const [archiveVehicleType, setArchiveVehicleType] = useState('');
  const [archiveStatus, setArchiveStatus] = useState('');

  const [editingDetection, setEditingDetection] = useState(null);
  const [correctionForm, setCorrectionForm] = useState({ plate: '', vehicle_type: '', load_type: '' });
  const [activeDossier, setActiveDossier] = useState(null);
  const [zoomedPhoto, setZoomedPhoto] = useState(null);

  const [showRecordingsModal, setShowRecordingsModal] = useState(false);
  const [recordingsList, setRecordingsList] = useState([]);
  const [recordingsLoading, setRecordingsLoading] = useState(false);
  const [activeVideoUrl, setActiveVideoUrl] = useState(null);
  const [recordingsTotalMb, setRecordingsTotalMb] = useState(0);

  const wsRef = useRef(null);
  const reconnectTimeoutRef = useRef(null);
  const toastTimeoutRef = useRef(null);

  const showToast = useCallback((msg) => {
    setToastMessage(msg);
    if (toastTimeoutRef.current) clearTimeout(toastTimeoutRef.current);
    toastTimeoutRef.current = setTimeout(() => {
      setToastMessage('');
    }, 3500);
  }, []);

  const playChime = useCallback(() => {
    if (!audioEnabled) return;
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      const ctx = new AudioCtx();
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();

      osc.type = 'sine';
      osc.frequency.setValueAtTime(880, ctx.currentTime);
      osc.frequency.exponentialRampToValueAtTime(1320, ctx.currentTime + 0.12);

      gain.gain.setValueAtTime(0.2, ctx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.01, ctx.currentTime + 0.35);

      osc.connect(gain);
      gain.connect(ctx.destination);

      osc.start();
      osc.stop(ctx.currentTime + 0.35);
    } catch {
      return;
    }
  }, [audioEnabled]);

  const handleLogout = useCallback(() => {
    setToken('');
    setCurrentUser(null);
    localStorage.removeItem('gate_token');
    localStorage.removeItem('gate_user');
    setLoginForm({ username: '', password: '' });
    showToast('Officer signed out successfully.');
  }, [showToast]);

  const fetchData = useCallback(async (overrideToken) => {
    const activeToken = overrideToken || token;
    if (!activeToken) return;
    const headers = { Authorization: `Bearer ${activeToken}` };

    try {
      const statsRes = await fetch(`${API_BASE}/api/v1/stats/today`, { headers });
      if (statsRes.status === 401) {
        handleLogout();
        return;
      }
    } catch {
      return;
    }

    try {
      const pingStart = performance.now();
      const healthRes = await fetch(`${API_BASE}/api/v1/health/status`, { headers });
      const pingMs = Math.round(performance.now() - pingStart);
      if (healthRes.ok) {
        const hData = await healthRes.json();
        if (hData.devices && hData.devices.length > 0) {
          const dev = hData.devices[0];
          setHealth(dev);
          setLatency(dev.online ? pingMs : null);
        }
      } else {
        setLatency(null);
      }
    } catch {
      setLatency(null);
    }

    try {
      const detRes = await fetch(`${API_BASE}/api/v1/detections?limit=100`, { headers });
      if (detRes.ok) {
        const detData = await detRes.json();
        const uniqueMap = new Map();
        for (const item of detData.items || []) {
          uniqueMap.set(item.id, item);
        }
        setDetections(Array.from(uniqueMap.values()));
        setNowMs(Date.now());
      }
    } catch {
      return;
    }
  }, [token, handleLogout]);

  useEffect(() => {
    fetch(`${API_BASE}/health`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (d && typeof d.demo_mode === 'boolean') {
          setDemoMode(d.demo_mode);
        }
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!token) return;
    const timer = setTimeout(() => {
      fetchData();
    }, 0);
    const interval = setInterval(() => {
      fetchData();
    }, 4000);
    return () => {
      clearTimeout(timer);
      clearInterval(interval);
    };
  }, [token, fetchData]);

  useEffect(() => {
    fetch(`${API_BASE}/health`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (d && typeof d.demo_mode === 'boolean') {
          setDemoMode(d.demo_mode);
        }
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!token) return;

    let isUnmounted = false;

    const connectWebSocket = () => {
      if (isUnmounted) return;
      const wsUrl = `${WS_BASE}/ws/live?token=${token}`;
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        if (!isUnmounted) setWsConnected(true);
      };

      ws.onmessage = (event) => {
        try {
          const message = JSON.parse(event.data);
          if (message.type === 'detection.created') {
            playChime();
            const newDetection = { ...message.data, isNew: true };
            setNowMs(Date.now());
            setDetections((prev) => [newDetection, ...prev.filter((d) => d.id !== newDetection.id)]);
          } else if (message.type === 'detection.updated') {
            setDetections((prev) =>
              prev.map((d) => (d.id === message.data.id ? { ...d, ...message.data } : d))
            );
          } else if (message.type === 'health.updated') {
            setHealth((prev) => ({ ...prev, ...message.data, online: true }));
          } else if (message.type === 'register.cleared') {
            setDetections([]);
          }
        } catch {
          return;
        }
      };

      ws.onclose = (event) => {
        if (!isUnmounted) {
          setWsConnected(false);
          if (event.code === 1008) {
            handleLogout();
          } else {
            reconnectTimeoutRef.current = setTimeout(connectWebSocket, 3000);
          }
        }
      };

      ws.onerror = () => {
        if (!isUnmounted) setWsConnected(false);
      };
    };

    connectWebSocket();

    return () => {
      isUnmounted = true;
      if (reconnectTimeoutRef.current) clearTimeout(reconnectTimeoutRef.current);
      if (wsRef.current) wsRef.current.close();
    };
  }, [token, playChime, handleLogout]);

  const handleLogin = async (e, directUser, directPass) => {
    if (e) e.preventDefault();
    setLoginError('');
    setLoginLoading(true);
    const u = (directUser || loginForm.username || '').trim();
    const p = directPass || loginForm.password || '';

    try {
      const res = await fetch(`${API_BASE}/api/v1/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username: u, password: p }),
      });

      if (res.ok) {
        const data = await res.json();
        setToken(data.access_token);
        setCurrentUser(data.user);
        localStorage.setItem('gate_token', data.access_token);
        localStorage.setItem('gate_user', JSON.stringify(data.user));
        showToast(`Welcome, ${data.user.username} (${data.user.role.toUpperCase()})`);
        return data.access_token;
      }
      const err = await res.json().catch(() => ({}));
      setLoginError(err.detail || 'Sign-in failed. Please verify credentials.');
    } catch {
      setLoginError('Could not reach authentication server. Please check connection.');
    } finally {
      setLoginLoading(false);
    }
    return null;
  };

  const fetchUsers = async () => {
    if (!token) return;
    try {
      const res = await fetch(`${API_BASE}/api/v1/users`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) {
        const data = await res.json();
        setUsersList(data);
      }
    } catch {
      return;
    }
  };

  const handleCreateUser = async (e) => {
    e.preventDefault();
    setUserFormError('');
    if (!newUserForm.username || !newUserForm.password) {
      setUserFormError('Please enter both username and password.');
      return;
    }
    try {
      const res = await fetch(`${API_BASE}/api/v1/users`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify(newUserForm),
      });
      if (res.ok) {
        showToast(`Office account '${newUserForm.username}' created successfully.`);
        setNewUserForm({ username: '', password: '', role: 'reviewer' });
        fetchUsers();
      } else {
        const err = await res.json().catch(() => ({}));
        setUserFormError(err.detail || 'Could not create account.');
      }
    } catch {
      setUserFormError('Network error while creating account.');
    }
  };

  const fetchRecordings = async () => {
    setRecordingsLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/v1/recordings`);
      if (res.ok) {
        const data = await res.json();
        setRecordingsList(data.recordings || []);
        setRecordingsTotalMb(data.total_size_mb || 0);
      }
    } catch (err) {
      console.error('Failed to fetch recordings', err);
    } finally {
      setRecordingsLoading(false);
    }
  };

  const handleHeartbeatPing = async () => {
    try {
      const pingStart = performance.now();
      const res = await fetch(`${API_BASE}/api/v1/health/status`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      const pingMs = Math.round(performance.now() - pingStart);
      if (res.ok) {
        const data = await res.json();
        if (data.devices && data.devices.length > 0) {
          setHealth(data.devices[0]);
          setLatency(data.devices[0].online ? pingMs : null);
        }
        showToast(`Hardware telemetry synced (${pingMs}ms latency)`);
      }
    } catch {
      showToast('Telemetry server currently unreachable.');
    }
  };

  const handleGenerateDemoPass = async () => {
    if (!demoMode || currentUser?.role !== 'admin') return;
    setIsSimulating(true);
    try {
      const res = await fetch(`${API_BASE}/api/v1/events/simulate`, {
        method: 'POST',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (res.ok) {
        const created = await res.json();
        showToast(`Sample pass generated: ${created.plate} (${formatVehicleType(created.vehicle_type)})`);
        fetchData();
      } else {
        const err = await res.json().catch(() => ({}));
        showToast(err.detail || 'Sample pass generation denied.');
      }
    } catch {
      showToast('Could not reach demo pass endpoint.');
    } finally {
      setIsSimulating(false);
    }
  };

  const handleClearRegister = async () => {
    if (!window.confirm('Clear all test detections and reset day counter?')) return;
    try {
      const res = await fetch(`${API_BASE}/api/v1/detections/clear-all`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) {
        setDetections([]);
        showToast('Register cleared and counter reset.');
      }
    } catch {
      alert('Could not clear register.');
    }
  };

  const startLiveCamera = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'environment', width: { ideal: 1920 }, height: { ideal: 1080 } },
        audio: false,
      });
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        videoRef.current.play();
        setCameraStreamActive(true);
      }
    } catch (err) {
      console.warn('Direct mediaDevices camera not accessible:', err);
      showToast('Live stream unavailable. Tap "Select / Capture Photo" below.');
    }
  };

  const stopLiveCamera = () => {
    if (videoRef.current && videoRef.current.srcObject) {
      const tracks = videoRef.current.srcObject.getTracks();
      tracks.forEach((track) => track.stop());
      videoRef.current.srcObject = null;
    }
    setCameraStreamActive(false);
  };

  const snapFromLiveCamera = () => {
    if (!videoRef.current || !canvasRef.current) return;
    const video = videoRef.current;
    const canvas = canvasRef.current;
    canvas.width = video.videoWidth || 1280;
    canvas.height = video.videoHeight || 720;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob(
      (blob) => {
        if (blob) {
          const file = new File([blob], 'mobile_snap.jpg', { type: 'image/jpeg' });
          setCapturePhotoFile(file);
          setCapturePhotoPreview(URL.createObjectURL(blob));
          stopLiveCamera();
        }
      },
      'image/jpeg',
      0.92
    );
  };

  const handleCaptureFileSelect = (e) => {
    const file = e.target.files?.[0];
    if (file) {
      setCapturePhotoFile(file);
      setCapturePhotoPreview(URL.createObjectURL(file));
      stopLiveCamera();
    }
  };

  const handleSubmitCapture = async (e) => {
    e?.preventDefault();
    if (!capturePhotoFile) {
      alert('Please snap or select a vehicle photo first.');
      return;
    }
    setIsCapturing(true);
    try {
      const formData = new FormData();
      formData.append('photo', capturePhotoFile);
      if (captureCargoFile) {
        formData.append('cargo_photo', captureCargoFile);
      }
      if (capturePlate.trim()) {
        formData.append('plate', capturePlate.trim());
      }
      formData.append('vehicle_type', captureVehicleType);
      formData.append('vehicle_color', captureColor);
      formData.append('load_type', captureLoadType);

      const res = await fetch(`${API_BASE}/api/v1/events/capture`, {
        method: 'POST',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        body: formData,
      });

      if (res.ok) {
        const created = await res.json();
        showToast(`Pass #${created.day_serial} logged with 3 evidentiary photos.`);
        setShowCaptureModal(false);
        setCapturePhotoFile(null);
        setCapturePhotoPreview(null);
        setCaptureCargoFile(null);
        setCapturePlate('');
        stopLiveCamera();
        fetchData();
      } else {
        const err = await res.json();
        alert(err.detail || 'Could not process photo capture.');
      }
    } catch {
      alert('Network error while uploading photo.');
    } finally {
      setIsCapturing(false);
    }
  };

  const handleCorrectionSubmit = async (e) => {
    e.preventDefault();
    if (!editingDetection) return;
    try {
      const res = await fetch(`${API_BASE}/api/v1/detections/${editingDetection.id}`, {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify(correctionForm),
      });
      if (res.ok) {
        const updated = await res.json();
        setDetections((prev) => prev.map((d) => (d.id === updated.id ? updated : d)));
        setEditingDetection(null);
        showToast(`Pass #${updated.day_serial} updated successfully`);
        fetchData();
      } else {
        const err = await res.json();
        alert(err.detail || 'Correction could not be saved.');
      }
    } catch {
      alert('Network error while updating record.');
    }
  };

  const handleExportCSV = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/v1/detections/export.csv`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!res.ok) {
        showToast('Export requires Reviewer or Admin permissions.');
        return;
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'detections_export.csv';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch {
      showToast('Failed to export CSV.');
    }
  };

  const handleQuickVerify = async (detectionId) => {
    if (!token || !currentUser) {
      showToast('Officer authentication required to verify passes');
      handleLogout();
      return;
    }
    try {
      const res = await fetch(`${API_BASE}/api/v1/detections/${detectionId}`, {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ status: 'verified' }),
      });
      if (res.ok) {
        const updated = await res.json();
        setDetections((prev) => prev.map((d) => (d.id === updated.id ? updated : d)));
        if (activeDossier && activeDossier.id === updated.id) {
          setActiveDossier(updated);
        }
        showToast(`Pass #${updated.day_serial} verified & cleared`);
        fetchData();
      } else if (res.status === 401 || res.status === 403) {
        showToast('Officer session expired or unauthorized. Please sign in.');
        handleLogout();
      } else {
        const err = await res.json();
        alert(err.detail || 'Could not verify pass. Officer login may be required.');
      }
    } catch {
      alert('Network error while verifying record.');
    }
  };

  const live24hDetections = detections.filter((d) => {
    const t = parseUtcDate(d.captured_at).getTime();
    const diff = nowMs - t;
    return diff <= 86400000 && diff >= -600000;
  });

  const liveStats = {
    vehicles: live24hDetections.length,
    heavyVehicles: live24hDetections.filter((d) =>
      ['truck', 'bus'].includes(normalizeVehicleType(d.vehicle_type))
    ).length,
    passengerVehicles: live24hDetections.filter((d) =>
      ['car', 'motorcycle', 'auto_rickshaw', 'van'].includes(normalizeVehicleType(d.vehicle_type))
    ).length,
    needs_review: live24hDetections.filter((d) => d.status === 'needs_review').length,
  };

  const filteredLiveDetections = live24hDetections.filter((d) => {
    if (searchPlate && !(d.plate || d.plate_raw || '').toLowerCase().includes(searchPlate.toLowerCase())) {
      return false;
    }
    if (filterVehicleType) {
      const normType = normalizeVehicleType(d.vehicle_type);
      if (filterVehicleType === 'heavy') {
        if (!['truck', 'bus'].includes(normType)) return false;
      } else if (filterVehicleType === 'passenger') {
        if (!['car', 'motorcycle', 'auto_rickshaw', 'van'].includes(normType)) return false;
      } else if (normType !== filterVehicleType) {
        return false;
      }
    }
    if (filterStatus && d.status !== filterStatus) return false;
    return true;
  });

  const applyArchivePreset = (presetId) => {
    setArchivePreset(presetId);
    setArchivePage(1);
    if (presetId === 'custom') {
      setShowScheduleModal(true);
      return;
    }
    const nextRange = computeDateRange(presetId);
    if (nextRange) {
      setArchiveRange(nextRange);
    }
  };

  const archiveFilteredDetections = detections.filter((d) => {
    const t = parseUtcDate(d.captured_at).getTime();
    const startMs = archiveRange.start ? new Date(archiveRange.start).setHours(0, 0, 0, 0) : 0;
    const endMs = archiveRange.end ? new Date(archiveRange.end).setHours(23, 59, 59, 999) : Infinity;
    if (t < startMs || t > endMs) return false;

    if (archiveSearchPlate && !(d.plate || d.plate_raw || '').toLowerCase().includes(archiveSearchPlate.toLowerCase())) {
      return false;
    }
    if (archiveVehicleType && normalizeVehicleType(d.vehicle_type) !== archiveVehicleType) return false;
    if (archiveStatus && d.status !== archiveStatus) return false;
    return true;
  });

  const archiveTotals = {
    total: archiveFilteredDetections.length,
    heavyVehicles: archiveFilteredDetections.filter((d) =>
      ['truck', 'bus'].includes(normalizeVehicleType(d.vehicle_type))
    ).length,
    needsReview: archiveFilteredDetections.filter((d) => d.status === 'needs_review').length,
    stoppedPasses: archiveFilteredDetections.filter((d) => d.speed_kph === 0).length,
  };

  const totalArchivePages = Math.max(1, Math.ceil(archiveFilteredDetections.length / archivePageSize));
  const paginatedArchive = archiveFilteredDetections.slice(
    (archivePage - 1) * archivePageSize,
    archivePage * archivePageSize
  );

  const formatArchiveRangeLabel = () => {
    if (!archiveRange.start || !archiveRange.end) return 'Select Date Range';
    const opts = { day: 'numeric', month: 'short', year: 'numeric' };
    return `${archiveRange.start.toLocaleDateString('en-IN', opts)} — ${archiveRange.end.toLocaleDateString('en-IN', opts)}`;
  };

  const handleExportArchiveCSV = () => {
    if (archiveFilteredDetections.length === 0) {
      alert('No records to export in the selected date range.');
      return;
    }
    const headers = [
      'Pass #',
      'Plate Number',
      'Vehicle Class',
      'Color',
      'Speed (km/h)',
      'Direction',
      'Cargo Type',
      'Transit Time IST',
      'Status',
      'ANPR Confidence',
    ];
    const rows = archiveFilteredDetections.map((d) => [
      d.day_serial || d.id,
      d.plate || d.plate_raw || 'UNKNOWN',
      formatVehicleType(d.vehicle_type),
      d.vehicle_color || 'Unknown',
      d.speed_kph != null ? d.speed_kph : 'N/A',
      d.direction || 'N/A',
      d.load_type || 'N/A',
      formatTransitTime(d.captured_at),
      d.status,
      `${Math.round((d.plate_conf || 1) * 100)}%`,
    ]);
    const csvContent =
      'data:text/csv;charset=utf-8,' +
      [headers.join(','), ...rows.map((e) => e.map((v) => `"${v}"`).join(','))].join('\n');
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement('a');
    link.setAttribute('href', encodedUri);
    link.setAttribute(
      'download',
      `AVGMS_Archive_${archiveRange.start.toISOString().slice(0, 10)}_to_${archiveRange.end.toISOString().slice(0, 10)}.csv`
    );
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    showToast(`Exported ${archiveFilteredDetections.length} archive records to CSV`);
  };

  if (!token) {
    return (
      <LoginPortal
        loginForm={loginForm}
        setLoginForm={setLoginForm}
        loginError={loginError}
        loginLoading={loginLoading}
        demoMode={demoMode}
        onSubmit={handleLogin}
      />
    );
  }

  return (
    <div className="gov-app-shell">
      {demoMode && (
        <div className="border-b border-amber-300 bg-amber-50 px-4 py-2 text-center text-xs font-semibold text-amber-900">
          DEMO MODE ACTIVE — Running on isolated demo database &amp; media directory with synthetic sample vehicle data. Live camera stream not required.
        </div>
      )}
      {toastMessage && (
        <div className="gov-toast">
          <Check size={16} color="var(--forest-green-400)" />
          <span>{toastMessage}</span>
        </div>
      )}

      <HeaderBar
        wsConnected={wsConnected}
        health={health}
        latency={latency}
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        liveCount={live24hDetections.length}
        totalCount={detections.length}
        audioEnabled={audioEnabled}
        setAudioEnabled={setAudioEnabled}
        demoMode={demoMode}
        isSimulating={isSimulating}
        currentUser={currentUser}
        onHeartbeatPing={handleHeartbeatPing}
        onGenerateDemoPass={handleGenerateDemoPass}
        onOpenCapture={() => {
          setShowCaptureModal(true);
          setCapturePhotoFile(null);
          setCapturePhotoPreview(null);
        }}
        onOpenUsers={() => {
          setShowUsersModal(true);
          fetchUsers();
        }}
        onLogout={handleLogout}
      />

      {activeTab === 'live_24h' && (
        <LiveMonitorTab
          liveStats={liveStats}
          filteredLiveDetections={filteredLiveDetections}
          searchPlate={searchPlate}
          setSearchPlate={setSearchPlate}
          filterVehicleType={filterVehicleType}
          setFilterVehicleType={setFilterVehicleType}
          filterStatus={filterStatus}
          setFilterStatus={setFilterStatus}
          viewMode={viewMode}
          setViewMode={setViewMode}
          currentUser={currentUser}
          onExportCSV={handleExportCSV}
          onOpenRecordings={() => {
            setShowRecordingsModal(true);
            fetchRecordings();
          }}
          onClearRegister={handleClearRegister}
          onZoomPhoto={setZoomedPhoto}
          onOpenDossier={setActiveDossier}
          onQuickVerify={handleQuickVerify}
          onEditDetection={(d) => {
            setEditingDetection(d);
            setCorrectionForm({
              plate: d.plate || d.plate_raw,
              vehicle_type: d.vehicle_type,
              load_type: d.load_type,
            });
          }}
        />
      )}

      {activeTab === 'archives' && (
        <ArchivesTab
          archiveRangeLabel={formatArchiveRangeLabel()}
          archivePreset={archivePreset}
          applyArchivePreset={applyArchivePreset}
          onOpenScheduleModal={() => setShowScheduleModal(true)}
          archiveTotals={archiveTotals}
          archiveSearchPlate={archiveSearchPlate}
          setArchiveSearchPlate={setArchiveSearchPlate}
          archiveVehicleType={archiveVehicleType}
          setArchiveVehicleType={setArchiveVehicleType}
          archiveStatus={archiveStatus}
          setArchiveStatus={setArchiveStatus}
          archivePage={archivePage}
          setArchivePage={setArchivePage}
          archivePageSize={archivePageSize}
          totalArchivePages={totalArchivePages}
          archiveFilteredDetections={archiveFilteredDetections}
          paginatedArchive={paginatedArchive}
          onExportArchiveCSV={handleExportArchiveCSV}
          onZoomPhoto={setZoomedPhoto}
          onOpenDossier={setActiveDossier}
        />
      )}

      {showScheduleModal && (
        <div className="gov-modal-backdrop" onClick={() => setShowScheduleModal(false)}>
          <div onClick={(e) => e.stopPropagation()}>
            <ScheduleDate
              initialRange={archiveRange}
              onApply={(range) => {
                setArchiveRange(range);
                setArchivePage(1);
                setShowScheduleModal(false);
                showToast('Audit date range updated successfully');
              }}
              onCancel={() => setShowScheduleModal(false)}
            />
          </div>
        </div>
      )}

      <DossierModal
        detection={activeDossier}
        onClose={() => setActiveDossier(null)}
        onDownloadPhotos={(d) => downloadEvidencePhotos(d, showToast)}
        onZoomPhoto={setZoomedPhoto}
        onQuickVerify={handleQuickVerify}
      />

      <PhotoZoomModal
        zoomedPhoto={zoomedPhoto}
        onClose={() => setZoomedPhoto(null)}
      />

      <RecordingsModal
        isOpen={showRecordingsModal}
        onClose={() => setShowRecordingsModal(false)}
        recordingsList={recordingsList}
        recordingsLoading={recordingsLoading}
        recordingsTotalMb={recordingsTotalMb}
        activeVideoUrl={activeVideoUrl}
        setActiveVideoUrl={setActiveVideoUrl}
        onRefresh={fetchRecordings}
      />

      <UsersModal
        isOpen={showUsersModal}
        onClose={() => setShowUsersModal(false)}
        usersList={usersList}
        newUserForm={newUserForm}
        setNewUserForm={setNewUserForm}
        userFormError={userFormError}
        onCreateUser={handleCreateUser}
      />

      <CorrectionModal
        detection={editingDetection}
        correctionForm={correctionForm}
        setCorrectionForm={setCorrectionForm}
        onClose={() => setEditingDetection(null)}
        onSubmit={handleCorrectionSubmit}
      />

      <CaptureModal
        isOpen={showCaptureModal}
        onClose={() => {
          stopLiveCamera();
          setShowCaptureModal(false);
        }}
        canvasRef={canvasRef}
        fileInputRef={fileInputRef}
        videoRef={videoRef}
        cameraStreamActive={cameraStreamActive}
        capturePhotoPreview={capturePhotoPreview}
        capturePhotoFile={capturePhotoFile}
        isCapturing={isCapturing}
        capturePlate={capturePlate}
        setCapturePlate={setCapturePlate}
        captureVehicleType={captureVehicleType}
        setCaptureVehicleType={setCaptureVehicleType}
        captureColor={captureColor}
        setCaptureColor={setCaptureColor}
        captureLoadType={captureLoadType}
        setCaptureLoadType={setCaptureLoadType}
        onFileSelect={handleCaptureFileSelect}
        onStartLiveCamera={startLiveCamera}
        onStopLiveCamera={stopLiveCamera}
        onSnapFromLiveCamera={snapFromLiveCamera}
        onClearPhoto={() => {
          setCapturePhotoFile(null);
          setCapturePhotoPreview(null);
        }}
        onSubmit={handleSubmitCapture}
      />
    </div>
  );
}
