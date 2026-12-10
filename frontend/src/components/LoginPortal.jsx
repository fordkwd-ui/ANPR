import React from 'react';
import { Shield, AlertTriangle, User, Lock, RefreshCw, LogIn } from 'lucide-react';

export function LoginPortal({
  loginForm,
  setLoginForm,
  loginError,
  loginLoading,
  demoMode,
  onSubmit,
}) {
  return (
    <div className="min-h-screen flex items-center justify-center p-6 bg-slate-50/60">
      <div className="w-full max-w-md rounded-2xl bg-white border border-slate-200/90 shadow-xl shadow-slate-900/5 overflow-hidden">
        {demoMode && (
          <div className="border-b border-amber-300 bg-amber-50 px-4 py-2 text-center text-[11px] font-semibold text-amber-900">
            DEMO MODE ACTIVE — Isolated demo database &amp; synthetic data
          </div>
        )}
        <div className="px-8 pt-8 pb-6 border-b border-slate-100 text-center">
          <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-emerald-700 text-white shadow-sm shadow-emerald-900/20">
            <Shield size={24} />
          </div>
          <p className="text-[11px] font-semibold uppercase tracking-widest text-emerald-700">
            Automated Number Plate Recognition
          </p>
          <h1 className="mt-1.5 text-2xl font-bold tracking-tight text-slate-900">
            Gate ANPR Portal
          </h1>
          <p className="mt-1 text-xs text-slate-500">
            Sign in with authorized credentials to access live gate logs and vehicle evidence.
          </p>
        </div>

        <form onSubmit={onSubmit} className="p-8 space-y-5">
          {loginError && (
            <div
              role="alert"
              className="flex items-center gap-2.5 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs font-medium text-red-700"
            >
              <AlertTriangle size={15} className="shrink-0" />
              <span>{loginError}</span>
            </div>
          )}

          <div className="space-y-1.5">
            <label
              htmlFor="login-username"
              className="block text-xs font-semibold text-slate-700"
            >
              Username
            </label>
            <div className="relative">
              <User
                size={15}
                className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
              />
              <input
                id="login-username"
                type="text"
                placeholder="Enter username"
                value={loginForm.username}
                onChange={(e) => setLoginForm({ ...loginForm, username: e.target.value })}
                className="w-full rounded-lg border border-slate-200 bg-white pl-9 pr-3 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-emerald-600 focus:outline-none focus:ring-2 focus:ring-emerald-600/15 transition"
                required
                autoFocus
              />
            </div>
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="login-password"
              className="block text-xs font-semibold text-slate-700"
            >
              Password
            </label>
            <div className="relative">
              <Lock
                size={15}
                className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
              />
              <input
                id="login-password"
                type="password"
                placeholder="Enter password"
                value={loginForm.password}
                onChange={(e) => setLoginForm({ ...loginForm, password: e.target.value })}
                className="w-full rounded-lg border border-slate-200 bg-white pl-9 pr-3 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-emerald-600 focus:outline-none focus:ring-2 focus:ring-emerald-600/15 transition"
                required
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={loginLoading}
            className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-emerald-700 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-emerald-800 focus:outline-none focus:ring-2 focus:ring-emerald-600/30 disabled:opacity-60 transition cursor-pointer"
          >
            {loginLoading ? (
              <>
                <RefreshCw size={15} className="animate-spin" />
                <span>Verifying...</span>
              </>
            ) : (
              <>
                <LogIn size={15} />
                <span>Sign In</span>
              </>
            )}
          </button>
        </form>

        <div className="border-t border-slate-100 bg-slate-50/70 px-8 py-4 text-center">
          <p className="text-[11px] text-slate-500">
            Session activity and evidence access are audit logged.
          </p>
        </div>
      </div>
    </div>
  );
}
