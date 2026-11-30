import { useState } from 'react'
import { ArrowLeft, Eye, EyeOff, ShieldCheck, UserRound } from 'lucide-react'
import { loginUser, registerUser } from '../services/auth'
const roles = [{ value: 'player', label: 'Player' }, { value: 'team', label: 'Team manager' }, { value: 'organizer', label: 'Organizer' }]
export default function AuthPanel({ onBack, onAuthenticated }) {
  const [mode, setMode] = useState('login'), [fullName, setFullName] = useState('')
  const [email, setEmail] = useState(''), [password, setPassword] = useState('')
  const [role, setRole] = useState('player'), [showPassword, setShowPassword] = useState(false)
  const [busy, setBusy] = useState(false), [error, setError] = useState('')
  async function submit(event) {
    event.preventDefault(); setError(''); setBusy(true)
    try {
      const result = mode === 'register'
        ? await registerUser({ full_name: fullName, email, password, role })
        : await loginUser({ email, password })
      onAuthenticated(result)
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  return <main className="auth-page wrap">
    <button className="back-link" onClick={onBack}><ArrowLeft size={16}/> Back to PLAYORA</button>
    <section className="auth-card">
      <div className="auth-art"><div className="kicker"><span className="kicker-line"/> YOUR NEXT MATCH STARTS HERE</div><h1>ENTER THE<br/><em>ARENA.</em></h1><p>One account. Your squad. Every game you love.</p><div className="auth-art-mark"><ShieldCheck size={115} strokeWidth={0.8}/></div><span className="auth-art-caption">PLAYORA / PLAYER NETWORK</span></div>
      <div className="auth-form-side"><div className="auth-icon"><UserRound/></div><div className="kicker"><span className="kicker-line"/> {mode === 'login' ? 'WELCOME BACK' : 'JOIN THE COMMUNITY'}</div><h2>{mode === 'login' ? 'Good to see you.' : 'Create your account.'}</h2><p className="form-subtitle">{mode === 'login' ? 'Log in and get back in the game.' : 'Set up your PLAYORA identity in a minute.'}</p>
        <form onSubmit={submit}>
          {mode === 'register' && <><label>Full name<input value={fullName} onChange={e => setFullName(e.target.value)} placeholder="Your name" minLength="2" maxLength="100" required/></label><label>Account type<select value={role} onChange={e => setRole(e.target.value)}>{roles.map(r => <option value={r.value} key={r.value}>{r.label}</option>)}</select></label></>}
          <label>Email address<input type="email" value={email} onChange={e => setEmail(e.target.value)} placeholder="you@example.com" autoComplete="email" required/></label>
          <label>Password<span className="password-wrap"><input type={showPassword ? 'text' : 'password'} value={password} onChange={e => setPassword(e.target.value)} placeholder={mode === 'register' ? 'At least 8 characters' : 'Enter your password'} minLength={mode === 'register' ? 8 : undefined} autoComplete={mode === 'register' ? 'new-password' : 'current-password'} required/><button type="button" onClick={() => setShowPassword(!showPassword)} aria-label="Toggle password visibility">{showPassword ? <EyeOff size={17}/> : <Eye size={17}/>}</button></span></label>
          {error && <div className="form-error" role="alert">{error}</div>}<button className="btn btn-primary auth-submit" disabled={busy}>{busy ? 'Please wait…' : mode === 'login' ? 'Log in to PLAYORA' : 'Create account'} <span>→</span></button>
        </form>
        <p className="auth-switch">{mode === 'login' ? 'New to PLAYORA?' : 'Already have an account?'} <button onClick={() => { setMode(mode === 'login' ? 'register' : 'login'); setError('') }}>{mode === 'login' ? 'Create an account' : 'Log in'}</button></p><small className="auth-note">By continuing, you agree to follow fair-play rules and community guidelines.</small>
      </div>
    </section>
  </main>
}
