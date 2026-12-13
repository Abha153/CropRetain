import React, { useEffect, useState } from 'react'
import { api } from '../api/client'
import { useI18n } from '../i18n/I18nContext'

const STATS = ['successful_logins', 'failed_logins', 'blocked_attempts', 'new_device_logins', 'suspicious_events', 'unique_users', 'active_sessions']
const EVENTS = ['login', 'login_failed', 'login_blocked', 'register', 'logout', 'session_revoked']
const field = 'border border-black/10 dark:border-white/15 rounded-lg px-2 py-1.5 text-sm bg-white dark:bg-ink'
const EMPTY = { search: '', role: '', event: '', success: '', suspicious: '', date_from: '', date_to: '', page: 1 }

/** Admin-only view; the API enforces the admin role on every call. */
export default function LoginMonitor({ token }) {
  const { t } = useI18n()
  const [filters, setFilters] = useState(EMPTY)
  const [data, setData] = useState(null)
  const [stats, setStats] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api.adminLoginStats(token).then(setStats).catch(e => setError(e.message))
  }, [token])

  useEffect(() => {
    let live = true
    const timer = setTimeout(() => {
      api.adminLoginEvents(token, filters)
        .then(d => { if (live) { setData(d); setError('') } })
        .catch(e => { if (live) setError(e.message) })
    }, 300)
    return () => { live = false; clearTimeout(timer) }
  }, [token, filters])

  const set = (key) => (e) => setFilters(f => ({ ...f, page: 1, [key]: e.target.value }))
  const page = filters.page
  const go = (n) => setFilters(f => ({ ...f, page: n }))

  return (
    <section className="mt-8">
      <h2 className="font-display text-xl font-bold mb-3">{t('security.monitor')}</h2>
      {error && <div role="alert" className="text-sm text-red-700 dark:text-red-300 mb-2">{error}</div>}
      {stats && (
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2 mb-3">
          {STATS.map(k => (
            <div key={k} className="border border-black/10 dark:border-white/15 rounded-lg p-2">
              <div className="text-xl font-bold font-mono-data">{stats[k]}</div>
              <div className="text-xs opacity-70">{t(`security.stat.${k}`)}</div>
            </div>
          ))}
        </div>
      )}
      <div className="flex flex-wrap gap-2 mb-3">
        <input className={field} placeholder={t('security.search')} aria-label={t('security.search')} value={filters.search} onChange={set('search')} maxLength={100} />
        <select className={field} value={filters.role} onChange={set('role')}>
          <option value="">{t('security.allRoles')}</option>
          {['farmer', 'buyer', 'transporter', 'admin', 'unknown'].map(r => <option key={r} value={r}>{r}</option>)}
        </select>
        <select className={field} value={filters.event} onChange={set('event')}>
          <option value="">{t('security.allEvents')}</option>
          {EVENTS.map(e => <option key={e} value={e}>{t(`security.event.${e}`)}</option>)}
        </select>
        <select className={field} value={filters.success} onChange={set('success')}>
          <option value="">{t('security.allResults')}</option>
          <option value="true">{t('security.success')}</option>
          <option value="false">{t('security.failed')}</option>
        </select>
        <select className={field} value={filters.suspicious} onChange={set('suspicious')}>
          <option value="">{t('security.allFlags')}</option>
          <option value="true">{t('security.suspiciousOnly')}</option>
        </select>
        <label className="text-xs flex items-center gap-1">{t('security.from')}<input type="date" className={field} value={filters.date_from} onChange={set('date_from')} /></label>
        <label className="text-xs flex items-center gap-1">{t('security.to')}<input type="date" className={field} value={filters.date_to} onChange={set('date_to')} /></label>
      </div>
      <div className="overflow-x-auto border border-black/10 dark:border-white/15 rounded-xl">
        <table className="w-full text-sm">
          <tbody>
            {data?.items.map(e => (
              <tr key={e.id} className="border-b border-black/5 dark:border-white/10">
                <td className="px-3 py-2 whitespace-nowrap font-mono-data text-xs">{new Date(e.timestamp).toISOString().replace('T', ' ').slice(0, 19)} UTC</td>
                <td className="px-3 py-2">{e.name || e.role}<div className="text-xs opacity-60">{e.email} · {e.role}{e.user_id ? ` #${e.user_id}` : ''}</div></td>
                <td className={`px-3 py-2 ${e.success ? '' : 'text-red-700 dark:text-red-300'}`}>
                  {t(`security.event.${e.event}`)}
                  <div className="text-xs">{[e.new_device && t('security.newDevice'), e.suspicious && t('security.suspicious')].filter(Boolean).join(' · ')}</div>
                </td>
                <td className="px-3 py-2 text-xs">{e.ip}<div className="opacity-60">{e.device}</div></td>
              </tr>
            ))}
            {data?.total === 0 && <tr><td className="px-3 py-3">{t('security.empty')}</td></tr>}
          </tbody>
        </table>
      </div>
      {data && (
        <div className="flex items-center gap-4 mt-2 text-sm">
          <button className="underline disabled:opacity-40" disabled={page === 1} onClick={() => go(page - 1)}>{t('security.prev')}</button>
          <span className="font-mono-data">{page} / {Math.max(1, Math.ceil(data.total / data.page_size))}</span>
          <button className="underline disabled:opacity-40" disabled={page * data.page_size >= data.total} onClick={() => go(page + 1)}>{t('security.next')}</button>
        </div>
      )}
    </section>
  )
}
