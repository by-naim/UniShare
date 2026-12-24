import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api/client';
import { useAuth } from '../auth/context';
import { useAsyncData } from '../hooks/useAsyncData';
import type { Submission } from '../types/api';

const primary = 'rounded-lg bg-forest px-4 py-2.5 text-sm font-semibold text-white hover:bg-forest-dark disabled:opacity-50';
const secondary = 'rounded-lg border border-warm-border bg-white px-4 py-2.5 text-sm font-semibold text-forest disabled:opacity-50';
const badge = {
  pending: 'bg-amber-50 text-amber-900',
  approved: 'bg-sage text-forest',
  rejected: 'bg-red-50 text-red-800',
};

export function SubmissionsPage({ admin = false }: { admin?: boolean }) {
  const { user, token, loading } = useAuth();
  if (loading) return <p className="max-w-5xl mx-auto px-4 py-12">Checking your account…</p>;
  if (!user || !token || (admin && user.role !== 'admin')) {
    return <section className="max-w-xl mx-auto px-4 py-16">
      <h1 className="text-2xl font-bold">{admin ? 'Administrator access' : 'Sign in to see your submissions'}</h1>
      <p className="mt-3 text-ink-muted">Submission records are private.</p>
      <Link to={user ? '/library' : '/login'} className="inline-block mt-5 text-forest underline">{user ? 'Return to library' : 'Sign in'}</Link>
    </section>;
  }
  return <SubmissionList key={user.id + ':' + admin} admin={admin} token={token} />;
}

function SubmissionList({ admin, token }: { admin: boolean; token: string }) {
  const [status, setStatus] = useState('pending');
  const [page, setPage] = useState(0);
  const [version, setVersion] = useState(0);
  const [selection, setSelection] = useState<{ item: Submission; decision: 'approved' | 'rejected' } | null>(null);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const load = useCallback((signal: AbortSignal) => api.getSubmissions(token, admin, status, page * 25, signal), [token, admin, status, page]);
  const result = useAsyncData(`${status}:${page}:${version}`, load);
  useEffect(() => {
    if (selection) document.getElementById('review-confirmation')?.focus();
  }, [selection]);

  async function download(item: Submission) {
    if (busy) return;
    setBusy(true); setError('');
    try {
      const blob = await api.downloadStagedDocument(token, item.id);
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url; link.download = item.original_filename; link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (err) { setError(err instanceof Error ? err.message : 'Download failed.'); }
    finally { setBusy(false); }
  }
  async function decide() {
    if (!selection || busy) return;
    setBusy(true); setError(''); setNotice('');
    try {
      await api.reviewSubmission(token, selection.item.id, selection.decision, reason.trim());
      setNotice(selection.decision === 'approved' ? 'Submission approved and published in the library.' : 'Submission rejected. The student can see the reason.');
      setSelection(null);
      if ((result.data?.items.length ?? 0) === 1 && page > 0 && status !== 'all') setPage(p => p - 1);
      setVersion(v => v + 1);
    } catch (err) { setError(err instanceof Error ? err.message : 'Review failed.'); }
    finally { setBusy(false); }
  }

  return <section className="max-w-5xl mx-auto px-4 sm:px-6 py-10">
    <p className="text-xs uppercase tracking-widest text-forest font-semibold">{admin ? 'Administration / Moderation' : 'Student workspace'}</p>
    <div className="mt-2 flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4">
      <div><h1 className="text-3xl sm:text-4xl font-bold">{admin ? 'Review submissions' : 'My submissions'}</h1>
        <p className="mt-2 text-ink-muted">{admin ? 'Inspect uploaded PDFs before publishing them to the library.' : 'Track the review status of the materials you submitted while signed in.'}</p></div>
      <Link className={secondary + ' shrink-0 self-start'} to={admin ? '/admin' : '/contribute'}>{admin ? 'Manage resources' : 'Submit material'}</Link>
    </div>
    <div className="mt-6 flex flex-wrap gap-3 items-center">
      {admin && <label className="text-sm font-semibold">Review status <select disabled={busy || !!selection} className="ml-2 rounded-md border border-warm-border bg-white px-3 py-2" value={status} onChange={e => {setStatus(e.target.value); setPage(0); setError(''); setNotice('');}}>
        <option value="pending">Pending</option><option value="approved">Approved</option><option value="rejected">Rejected</option><option value="all">All submissions</option>
      </select></label>}
      <button className={secondary} disabled={busy || !!selection} onClick={() => { setError(''); setVersion(v => v + 1); }}>Refresh</button>
      {result.data && <span className="text-sm text-ink-muted">{result.data.total} submissions</span>}
    </div>
    {notice && <p role="status" className="mt-4 rounded-lg bg-sage p-4 text-forest">{notice}</p>}
    {(error || result.error) && <p role="alert" className="mt-4 rounded-lg bg-red-50 p-4 text-red-800">{error || result.error}</p>}
    {selection && <div id="review-confirmation" tabIndex={-1} className="mt-5 rounded-xl border border-warm-border bg-white p-5 scroll-mt-24">
      <h2 className="font-bold text-lg">{selection.decision === 'approved' ? 'Publish this submission?' : 'Reject this submission?'}</h2>
      <p className="mt-2 text-sm break-words">“{selection.item.title}” {selection.decision === 'approved' ? 'will become publicly available.' : 'will not be published.'}</p>
      {selection.decision === 'rejected' && <label className="block text-sm font-medium mt-3">Rejection reason<textarea maxLength={500} rows={3} className="mt-1 block w-full rounded-md border border-warm-border p-3" value={reason} disabled={busy} onChange={e => setReason(e.target.value)} placeholder="Explain what needs to be corrected." /></label>}
      <div className="mt-4 flex flex-wrap gap-3"><button className={selection.decision === 'approved' ? primary : 'rounded-lg bg-red-700 px-4 py-2.5 text-white text-sm font-semibold disabled:opacity-50'} disabled={busy} onClick={decide}>{busy ? 'Saving…' : selection.decision === 'approved' ? 'Confirm approval' : 'Confirm rejection'}</button>
        <button className={secondary} disabled={busy} onClick={() => setSelection(null)}>Cancel</button></div>
    </div>}
    <div className="mt-6 rounded-xl border border-warm-border bg-white divide-y divide-warm-border">
      {result.loading ? <p className="p-6 text-ink-muted">Loading submissions…</p> : result.error ? <p className="p-6 text-ink-muted">Unable to load records.</p> : !result.data?.items.length ? <p className="p-6 text-ink-muted">{admin ? 'No submissions match this filter.' : 'No account-linked submissions yet. Send a study material to get started.'}</p> :
        result.data.items.map(item => <article className="p-5 sm:p-6" key={item.id}>
          <div className="flex flex-wrap items-center gap-3"><span className={'rounded-full px-2.5 py-1 text-xs font-semibold capitalize ' + badge[item.status]}>{item.status}</span><span className="text-xs text-ink-muted">#{item.id} · {new Date(item.created_at).toLocaleDateString()}</span></div>
          <h2 className="mt-2 text-lg font-bold break-words">{item.title}</h2>
          <p className="mt-1 text-sm text-ink-muted break-words">{item.course?.code} · {item.category?.name} · {item.original_filename}</p>
          {item.description && <p className="mt-2 text-sm break-words">{item.description}</p>}
          {admin && <p className="mt-2 text-sm text-ink-muted break-words">Contributor: {item.contributor_name || 'Anonymous'}</p>}
          {item.reviewed_at && <p className="mt-2 text-xs text-ink-muted">Reviewed {new Date(item.reviewed_at).toLocaleDateString()}</p>}
          {item.rejection_reason && <p className="mt-3 rounded-md bg-red-50 p-3 text-sm text-red-800 break-words">Reason: {item.rejection_reason}</p>}
          {admin && item.status === 'pending' && <div className="mt-4 flex flex-wrap gap-2">
            <button disabled={busy || !!selection} className={secondary} onClick={() => download(item)}>Download PDF</button>
            <button disabled={busy || !!selection} className={primary} onClick={() => {setSelection({item,decision:'approved'}); setReason(''); setError('');}}>Approve</button>
            <button disabled={busy || !!selection} className="rounded-lg border border-red-200 px-4 py-2.5 text-sm font-semibold text-red-800 disabled:opacity-50" onClick={() => {setSelection({item,decision:'rejected'}); setReason(''); setError('');}}>Reject</button>
          </div>}
        </article>)}
    </div>
    <div className="mt-5 flex items-center justify-between gap-3">
      <button className={secondary} disabled={page === 0 || busy || !!selection} onClick={() => setPage(p => p - 1)}>Previous</button>
      <span className="text-sm text-ink-muted">Page {page + 1}</span>
      <button className={secondary} disabled={!result.data || (page + 1) * 25 >= result.data.total || busy || !!selection} onClick={() => setPage(p => p + 1)}>Next</button>
    </div>
  </section>;
}
