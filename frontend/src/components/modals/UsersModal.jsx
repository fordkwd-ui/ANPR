import React from 'react';
import { Users, X, UserPlus } from 'lucide-react';

export function UsersModal({
  isOpen,
  onClose,
  usersList,
  newUserForm,
  setNewUserForm,
  userFormError,
  onCreateUser,
}) {
  if (!isOpen) return null;

  return (
    <div className="gov-modal-backdrop" onClick={onClose}>
      <div className="gov-modal-box" style={{ maxWidth: '580px' }} onClick={(e) => e.stopPropagation()}>
        <div className="gov-modal-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Users size={18} color="var(--forest-green-700)" />
            <h3 style={{ fontSize: '0.95rem', fontWeight: 700, color: '#0F172A' }}>
              Office Staff Logins &amp; Access Control
            </h3>
          </div>
          <button className="btn-gov-icon" onClick={onClose}>
            <X size={16} />
          </button>
        </div>
        <div className="gov-modal-body" style={{ maxHeight: '65vh', overflowY: 'auto' }}>
          <div style={{ marginBottom: '1rem' }}>
            <h4 style={{ fontSize: '0.8rem', fontWeight: 700, color: '#0F172A', marginBottom: '0.25rem' }}>
              Authorized Checkpost Accounts
            </h4>
            <p style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
              Only authorized personnel listed below can log into the ANPR portal.
            </p>
            <table className="gov-users-table">
              <thead>
                <tr>
                  <th>Username</th>
                  <th>Role</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {usersList.length === 0 ? (
                  <tr>
                    <td colSpan={3} style={{ textAlign: 'center', color: 'var(--text-muted)' }}>
                      Loading personnel list...
                    </td>
                  </tr>
                ) : (
                  usersList.map((u) => (
                    <tr key={u.id}>
                      <td style={{ fontWeight: 600 }}>{u.username}</td>
                      <td>
                        <span className={`gov-role-pill ${u.role}`}>{u.role}</span>
                      </td>
                      <td>
                        <span style={{ color: u.active ? '#16A34A' : '#DC2626', fontWeight: 600, fontSize: '0.72rem' }}>
                          {u.active ? '● Active' : '○ Inactive'}
                        </span>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          <div style={{ borderTop: '1px solid var(--gov-border-subtle)', paddingTop: '1rem' }}>
            <h4 style={{ fontSize: '0.8rem', fontWeight: 700, color: '#0F172A', marginBottom: '0.5rem' }}>
              Create New Officer Account
            </h4>
            {userFormError && (
              <div style={{ padding: '0.5rem 0.75rem', background: '#FEE2E2', color: '#DC2626', borderRadius: 'var(--radius-xs)', fontSize: '0.75rem', marginBottom: '0.65rem' }}>
                {userFormError}
              </div>
            )}
            <form onSubmit={onCreateUser} style={{ display: 'grid', gridTemplateColumns: '1fr 1fr auto', gap: '0.5rem', alignItems: 'end' }}>
              <div>
                <label style={{ display: 'block', fontSize: '0.7rem', fontWeight: 600, color: 'var(--text-secondary)', marginBottom: '0.25rem' }}>
                  Username
                </label>
                <input
                  type="text"
                  className="gov-search-input"
                  placeholder="e.g. officer_kumar"
                  value={newUserForm.username}
                  onChange={(e) => setNewUserForm({ ...newUserForm, username: e.target.value })}
                  required
                />
              </div>
              <div>
                <label style={{ display: 'block', fontSize: '0.7rem', fontWeight: 600, color: 'var(--text-secondary)', marginBottom: '0.25rem' }}>
                  Password
                </label>
                <input
                  type="password"
                  className="gov-search-input"
                  placeholder="Min 8 characters"
                  value={newUserForm.password}
                  onChange={(e) => setNewUserForm({ ...newUserForm, password: e.target.value })}
                  required
                />
              </div>
              <div>
                <label style={{ display: 'block', fontSize: '0.7rem', fontWeight: 600, color: 'var(--text-secondary)', marginBottom: '0.25rem' }}>
                  Role
                </label>
                <select
                  className="gov-search-input"
                  value={newUserForm.role}
                  onChange={(e) => setNewUserForm({ ...newUserForm, role: e.target.value })}
                >
                  <option value="reviewer">Reviewer (Officer)</option>
                  <option value="viewer">Viewer (Monitor)</option>
                  <option value="admin">Admin (Manager)</option>
                </select>
              </div>
              <div style={{ gridColumn: 'span 3', display: 'flex', justifyContent: 'flex-end', marginTop: '0.25rem' }}>
                <button type="submit" className="btn-gov primary" style={{ fontSize: '0.78rem' }}>
                  <UserPlus size={13} /> Add Officer Account
                </button>
              </div>
            </form>
          </div>
        </div>
        <div className="gov-modal-footer">
          <button type="button" className="btn-gov" onClick={onClose}>
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
