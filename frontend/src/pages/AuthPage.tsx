import { useState, type FormEvent } from 'react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { GraduationCap } from 'lucide-react';
import { useAuth } from '../auth/context';
import { api } from '../api/client';

const inputClass = 'w-full rounded-lg border border-warm-border bg-white px-3 py-2.5 text-sm focus:outline-2 focus:outline-forest';
export function AuthPage({ mode }: { mode: 'login' | 'register' }) {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const registering = mode === 'register';

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setError('');
    try {
      if (registering) {
        await api.register(name, email, password);
      }
      const account = await login(email, password);
      navigate(account.role === 'admin' ? '/admin' : '/library', { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to continue.');
    } finally { setBusy(false); }
  }

  if (user) return <Navigate to={user.role === 'admin' ? '/admin' : '/library'} replace />;
  return (
    <section className="max-w-md mx-auto px-4 py-14 sm:py-20">
      <div className="rounded-2xl border border-warm-border bg-white px-6 py-8 shadow-sm sm:px-9">
        <div className="w-12 h-12 flex items-center justify-center bg-sage rounded-xl text-forest mb-5"><GraduationCap size={26} /></div>
        <p className="text-xs font-semibold text-forest uppercase tracking-widest mb-2">UniShare account</p>
        <h1 className="text-3xl font-bold tracking-tight">{registering ? 'Create an account' : 'Welcome back'}</h1>
        <p className="text-ink-muted mt-2 text-sm">{registering ? 'Register as a student. The academic library remains open to everyone.' : 'Sign in to your UniShare account.'}</p>
        <form onSubmit={submit} className="mt-7 space-y-4">
          {registering && <label className="block text-sm font-medium">Full name<input required maxLength={100} autoComplete="name" value={name} onChange={e => setName(e.target.value)} className={inputClass + ' mt-1'} /></label>}
          <label className="block text-sm font-medium">Email address<input required type="email" maxLength={254} value={email} autoComplete="email" onChange={e => setEmail(e.target.value)} className={inputClass + ' mt-1'} /></label>
          <label className="block text-sm font-medium">Password<input required type="password" minLength={8} maxLength={128} autoComplete={registering ? 'new-password' : 'current-password'} value={password} onChange={e => setPassword(e.target.value)} className={inputClass + ' mt-1'} /></label>
          {registering && <p className="text-xs text-ink-muted">Use at least 8 characters. Administrator access is granted by the maintainer.</p>}
          {error && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}
          <button disabled={busy} className="w-full rounded-lg bg-forest hover:bg-forest-dark py-3 font-semibold text-white disabled:opacity-50" type="submit">{busy ? 'Please wait…' : registering ? 'Register' : 'Sign in'}</button>
        </form>
        <p className="mt-5 text-center text-sm text-ink-muted">
          {registering ? 'Already registered? ' : 'New to UniShare? '}
          <Link className="font-semibold text-forest underline" to={registering ? '/login' : '/register'}>{registering ? 'Sign in' : 'Create an account'}</Link>
        </p>
      </div>
    </section>
  );
}
