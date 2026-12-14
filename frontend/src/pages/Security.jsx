import React, { useCallback, useEffect, useState } from 'react'
import { api } from '../api/client'
import { useI18n } from '../i18n/I18nContext'

const when = (iso) => new Date(iso).toLocaleString()
const card = 'border border-black/10 dark:border-white/15 rounded-xl p-4 bg-white dark:bg-white/5'

export default function Security() {
  const { t } = useI18n()
  const [sessions, setSessions] = useState([])
  const [history, setHistory] = useState(null)
  const [page, setPage] = useState(1)
  const [error, setError] = useState('')

  const load = useCallback(() => {
    Promise.all([api.mySessions(), api.myLoginHistory(page)])
      .then(([s, h]) => { setSessions(s); setHistory(h); setError('') })
      .catch(e => setError(e.message))
  }, [page])

  useEffect(load, [load])

  const act = (promise) => promise.then(load).catch(e => setError(e.message))

  return (
    <div className="max-w-3xl space-y-6">
      <h1 className="font-display text-2xl font-bold">{t('security.title')}</h1>
      {error && <div role="alert" className="text-sm text-red-700 dark:text-red-300">{error}</div>}

      <section className={card}>
        <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
          <h2 className="font-bold">{t('security.sessions')}</h2>
          {sessions.length > 1 && (
            <button className="text-sm underline" onClick={() => act(api.revokeOtherSessions())}>{t('security.revokeOthers')}</button>
          )}
        </div>
        {sessions.map(s => (
          <div key={s.id} className="flex items-center justify-between gap-3 py-2 border-t border-black/5 dark:border-white/10 text-sm">
            <div className="min-w-0">
              <div className="font-semibold">{s.device}</div>
              <div className="text-xs opacity-70 break-all">{s.ip} · {t('security.lastSeen')}: {when(s.last_seen_at)}</div>
            </div>
            {s.current
              ? <span className="text-xs font-semibold">{t('security.current')}</span>
              : <button className="text-sm underline" onClick={() => act(api.revokeSession(s.id))}>{t('security.revoke')}</button>}
          </div>
        ))}
      </section>

      <section className={card}>
        <h2 className="font-bold mb-2">{t('security.history')}</h2>
        {history?.total === 0 && <p className="text-sm">{t('security.empty')}</p>}
        {history?.items.map(e => (
          <div key={e.id} className="py-2 border-t border-black/5 dark:border-white/10 text-sm">
            <span className={`font-semibold ${e.success ? '' : 'text-red-700 dark:text-red-300'}`}>{t(`security.event.${e.event}`)}</span>
            {e.new_device && <span className="ml-2 text-xs">{t('security.newDevice')}</span>}
            <div className="text-xs opacity-70 break-all">{when(e.timestamp)} · {e.ip} · {e.device}</div>
          </div>
        ))}
        {history && history.total > history.page_size && (
          <div className="flex gap-4 mt-3 text-sm">
            <button className="underline disabled:opacity-40" disabled={page === 1} onClick={() => setPage(page - 1)}>{t('security.prev')}</button>
            <button className="underline disabled:opacity-40" disabled={page * history.page_size >= history.total} onClick={() => setPage(page + 1)}>{t('security.next')}</button>
          </div>
        )}
      </section>
    </div>
  )
}
