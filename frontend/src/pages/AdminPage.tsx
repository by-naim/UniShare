import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { Files, Plus, Pencil, Trash2, ExternalLink } from 'lucide-react';
import { useAuth } from '../auth/context';
import { api } from '../api/client';
import type { Resource } from '../types/api';
import { useAsyncData } from '../hooks/useAsyncData';

const fieldClass = 'w-full rounded-md border border-warm-border bg-white px-3 py-2.5 text-sm mt-1 focus:outline-2 focus:outline-forest';
const buttonClass = 'inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-md bg-forest text-white text-sm font-semibold hover:bg-forest-dark disabled:opacity-50';
const pageSize = 20;

export function AdminPage() {
  const { user, token, loading: authLoading } = useAuth();
  const [page, setPage] = useState(0);
  const [query, setQuery] = useState('');
  const [search, setSearch] = useState('');
  const [version, setVersion] = useState(0);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [editing, setEditing] = useState<Resource | 'new' | null>(null);
  const [deleting, setDeleting] = useState<Resource | null>(null);
  const [busy, setBusy] = useState(false);
  const admin = user?.role === 'admin';
  useEffect(() => {
    const panel = document.getElementById(editing ? 'resource-editor' : deleting ? 'resource-delete' : '');
    if (panel) {
      panel.focus({ preventScroll: true });
      panel.scrollIntoView({ block: 'start' });
    }
  }, [editing, deleting]);


  const load = useCallback((signal: AbortSignal) => Promise.all([
    api.getCourses(undefined, signal),
    api.getCategories(signal),
    api.getResources({ q: search, offset: page * pageSize, limit: pageSize }, signal),
  ]), [search, page]);
  const result = useAsyncData(`${search}:${page}:${version}`, load, admin);
  const [courses, categories, data] = result.data ?? [[], [], null];
  const items = data?.items ?? [];
  const total = data?.total ?? 0;
  const loading = result.loading;

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !editing || busy) return;
    const form = new FormData(event.currentTarget);
    const file = form.get('file');
    if (file instanceof File && !file.size && !file.name) form.delete('file');
    setBusy(true); setError(''); setNotice('');
    try {
      await api.saveResource(token, form, editing === 'new' ? undefined : editing.id);
      setNotice(editing === 'new' ? 'Resource added to the library.' : 'Resource updated.');
      setEditing(null);
      setVersion(v => v + 1);
    } catch (err) { setError(err instanceof Error ? err.message : 'Unable to save resource.'); }
    finally { setBusy(false); }
  }

  async function remove() {
    if (!token || !deleting || busy) return;
    setBusy(true); setError(''); setNotice('');
    try {
      await api.deleteResource(token, deleting.id);
      setNotice('Resource deleted.');
      setDeleting(null);
      if (items.length === 1 && page > 0) setPage(p => p - 1);
      setVersion(v => v + 1);
    } catch (err) { setError(err instanceof Error ? err.message : 'Unable to delete resource.'); }
    finally { setBusy(false); }
  }

  if (authLoading) return <p className="max-w-5xl mx-auto px-4 py-12">Checking your account…</p>;
  if (!admin) return <section className="max-w-lg mx-auto px-4 py-16"><h1 className="text-2xl font-bold">Administrator access</h1><p className="mt-3 text-ink-muted">Only a maintainer can manage library records.</p>{!user ? <Link to="/login" className={buttonClass + ' mt-5'}>Sign in</Link> : <Link className="underline text-forest mt-5 inline-block" to="/library">Return to the library</Link>}</section>;
  const record = editing && editing !== 'new' ? editing : null;

  return (
    <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 sm:py-12">
      <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-4">
        <div><p className="text-xs uppercase tracking-widest font-semibold text-forest">Administration / Resource library</p><h1 className="text-3xl sm:text-4xl font-bold mt-2 tracking-tight">Manage resources</h1><p className="text-ink-muted mt-2">Create, view, edit and delete academic documents.</p></div>
        <button type="button" className={buttonClass} disabled={busy || loading || !courses.length || !categories.length} onClick={() => { setEditing('new'); setDeleting(null); setError(''); setNotice(''); }}><Plus size={18}/> Add resource</button>
      </div>
      <div className="mt-4"><Link to="/admin/submissions" className="inline-flex items-center gap-2 rounded-md border border-warm-border bg-white px-4 py-2 text-sm font-semibold text-forest">Review student submissions →</Link></div>
      <div className="mt-7 grid grid-cols-1 sm:grid-cols-3 gap-3">
        {[['Resources', total], ['Courses', courses.length], ['Categories', categories.length]].map(([label, value]) => <div key={label} className="border border-warm-border rounded-xl bg-white p-5"><p className="text-sm text-ink-muted">{label}{label === 'Resources' && search ? ' (filtered)' : ''}</p><p className="text-3xl font-bold mt-1 text-forest">{loading ? "—" : value}</p></div>)}
      </div>
      {notice && <p role="status" className="bg-sage border border-sage-dark rounded-lg p-3 mt-5 text-forest">{notice}</p>}
      {(error || result.error) && <p role="alert" className="bg-red-50 border border-red-200 rounded-lg p-3 mt-5 text-red-800">{error || result.error}</p>}
      {editing && <div id="resource-editor" tabIndex={-1} className="scroll-mt-24 mt-6 rounded-xl border border-warm-border bg-white p-5 sm:p-7">
        <h2 className="text-xl font-bold">{record ? 'Edit resource' : 'Add a resource'}</h2>
        <p className="text-sm text-ink-muted mt-1">Upload only documents you have permission to share.</p>
        <form onSubmit={save} key={record?.id ?? 'new'} className="grid gap-4 mt-5 sm:grid-cols-2">
          <label className="block text-sm font-medium sm:col-span-2">Title<input className={fieldClass} name="title" required minLength={3} maxLength={255} defaultValue={record?.title} /></label>
          <label className="block text-sm font-medium">Course<select className={fieldClass} required name="course_id" defaultValue={record?.course_id ?? ''}><option value="" disabled>Select course</option>{courses.map(c => <option key={c.id} value={c.id}>{c.code} — {c.name}</option>)}</select></label>
          <label className="block text-sm font-medium">Category<select className={fieldClass} required name="category_id" defaultValue={record?.category_id ?? ''}><option value="" disabled>Select category</option>{categories.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
          <label className="block text-sm font-medium sm:col-span-2">Description<textarea className={fieldClass} name="description" maxLength={1000} rows={3} defaultValue={record?.description ?? ''}/></label>
          <label className="block text-sm font-medium sm:col-span-2">{record ? 'Replace PDF (optional)' : 'PDF document'}<input className={fieldClass} type="file" name="file" accept=".pdf,application/pdf" required={!record}/><span className="block mt-1 text-xs text-ink-muted">Maximum 10 MB. {record && 'Current file: ' + record.original_filename}</span></label>
          <div className="sm:col-span-2 flex flex-wrap gap-3"><button className={buttonClass} disabled={busy} type="submit">{busy ? 'Saving…' : 'Save resource'}</button><button type="button" disabled={busy} onClick={() => setEditing(null)} className="rounded-md border border-warm-border px-4 py-2.5 text-sm font-semibold">Cancel</button></div>
        </form>
      </div>}
      {deleting && <div id="resource-delete" tabIndex={-1} className="scroll-mt-24 mt-6 p-5 bg-red-50 border border-red-200 rounded-xl" role="alert">
        <h2 className="font-bold text-red-900">Delete resource?</h2><p className="mt-2 text-sm text-red-800">“{deleting.title}” will be removed from the public library.</p>
        <div className="flex gap-3 mt-4"><button disabled={busy} onClick={remove} className="bg-red-700 text-white rounded-md px-4 py-2 font-semibold text-sm">{busy ? 'Deleting…' : 'Confirm delete'}</button><button disabled={busy} onClick={() => setDeleting(null)} className="border border-red-200 rounded-md px-4 py-2 text-sm">Cancel</button></div>
      </div>}
      <div className="mt-6 bg-white border border-warm-border rounded-xl overflow-hidden">
        <div className="p-4 sm:p-5 flex flex-col sm:flex-row sm:items-center gap-3 justify-between">
          <h2 className="font-bold text-lg flex gap-2 items-center"><Files size={20} className="text-forest"/> Resource records</h2>
          <form className="flex gap-2" onSubmit={e => { e.preventDefault(); setSearch(query.trim()); setPage(0); }}><input aria-label="Search records" className="min-w-0 flex-1 rounded-md border border-warm-border px-3 py-2 text-sm" value={query} onChange={e => setQuery(e.target.value)} placeholder="Search resources"/><button type="submit" className={buttonClass}>Search</button></form>
        </div>
        {loading ? <p className="p-5 text-ink-muted">Loading…</p> : !items.length ? <p className="p-5 text-ink-muted">No matching resources.</p> :
          <div className="divide-y divide-warm-border border-t border-warm-border">
            {items.map(resource => <div key={resource.id} className="p-4 sm:p-5 flex flex-col sm:flex-row sm:items-center gap-3">
              <div className="min-w-0 flex-1"><h3 className="font-semibold break-words">{resource.title}</h3><p className="text-sm text-ink-muted mt-1 break-words">{resource.course?.code} · {resource.category?.name} · {resource.original_filename}</p></div>
              <div className="flex flex-wrap gap-2 text-sm">
                <Link to={'/library/' + resource.id} className="flex items-center gap-1 px-3 py-2 rounded-md border border-warm-border text-forest"><ExternalLink size={15}/> View</Link>
                <button type="button" disabled={busy} onClick={() => {setEditing(resource); setDeleting(null); setError(''); setNotice('');}} className="flex items-center gap-1 px-3 py-2 rounded-md border border-warm-border text-forest"><Pencil size={15}/> Edit</button>
                <button type="button" disabled={busy} onClick={() => {setDeleting(resource); setEditing(null); setError(''); setNotice('');}} className="flex items-center gap-1 px-3 py-2 rounded-md border border-red-200 text-red-700"><Trash2 size={15}/> Delete</button>
              </div>
            </div>)}
          </div>}
        <div className="p-4 flex flex-wrap items-center justify-between gap-3 border-t border-warm-border text-sm"><span className="text-ink-muted">Page {page+1} of {Math.max(1, Math.ceil(total/pageSize))}</span><div className="flex gap-2"><button disabled={page===0 || loading} onClick={() => setPage(p => p-1)} className="px-3 py-2 border border-warm-border rounded-md disabled:opacity-40">Previous</button><button disabled={(page+1)*pageSize>=total || loading} onClick={() => setPage(p => p+1)} className="px-3 py-2 border border-warm-border rounded-md disabled:opacity-40">Next</button></div></div>
      </div>
    </section>
  );
}
