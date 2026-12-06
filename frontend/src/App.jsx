import { useState } from "react";
import {
  ArrowRight, BarChart3, Eye, EyeOff, LockKeyhole, Mail,
  ShieldCheck, Sparkles, TrendingUp, Users, ChartNoAxesCombined
} from "lucide-react";

export default function App() {
  const [mode, setMode] = useState("login");
  const [showPassword, setShowPassword] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [notice, setNotice] = useState("");

  const isSignup = mode === "signup";

  function switchMode(nextMode) {
    setMode(nextMode);
    setNotice("");
  }

  function handleSubmit(event) {
    event.preventDefault();
    if (!email.trim() || !password) {
      setNotice("Enter your email address and password to continue.");
      return;
    }
    if (isSignup && !name.trim()) {
      setNotice("Enter your name to create a workspace.");
      return;
    }
    setNotice("The frontend is ready. Secure sign-in is not connected yet; no account or session has been created.");
  }

  return (
    <main className="shell">
      <section className="story-panel" aria-label="SalesNex introduction">
        <div className="brand">
          <span className="brand-mark"><ChartNoAxesCombined size={21} /></span>
          <span>sales<span className="brand-accent">nex</span></span>
          <span className="brand-tag">ANALYTICS</span>
        </div>

        <div className="story-copy">
          <div className="eyebrow"><Sparkles size={14} /> CLARITY FOR EVERY SALE</div>
          <h1>Make every<br /><span>number count.</span></h1>
          <p className="story-lead">One calm, powerful place to understand your revenue, customers, and business momentum.</p>

          <div className="preview-card">
            <div className="preview-top">
              <div>
                <span className="muted-label">OVERVIEW PREVIEW</span>
                <h2>Business at a glance</h2>
              </div>
              <span className="live-dot">Sample</span>
            </div>
            <div className="metric-grid">
              <div className="metric">
                <span>Total revenue</span>
                <strong>₹2,48,560</strong>
                <small><TrendingUp size={13} /> Illustrative value</small>
              </div>
              <div className="metric">
                <span>Orders</span>
                <strong>1,248</strong>
                <small><BarChart3 size={13} /> Illustrative value</small>
              </div>
            </div>
            <div className="chart" aria-label="Illustrative revenue trend">
              {[32, 45, 38, 58, 50, 72, 62, 88, 68, 96, 78, 100].map((height, index) => (
                <span key={index} style={{ height: `${height}%` }} />
              ))}
            </div>
            <div className="chart-foot"><span>JAN</span><span>FEB</span><span>MAR</span><span>APR</span><span>MAY</span><span>JUN</span></div>
          </div>
        </div>

        <div className="story-footer">
          <span><ShieldCheck size={15} /> Private workspaces are part of the product roadmap</span>
          <span>BUILT FOR BETTER DECISIONS</span>
        </div>
      </section>

      <section className="auth-panel" aria-label={isSignup ? "Create account" : "Sign in"}>
        <div className="auth-topline">
          <span className="secure-label"><LockKeyhole size={14} /> SECURE WORKSPACE ACCESS</span>
          <span className="step-label">01 <i /> 02</span>
        </div>

        <div className="auth-content">
          <div className="welcome-icon"><Users size={22} /></div>
          <p className="eyebrow dark-eyebrow">{isSignup ? "START YOUR WORKSPACE" : "WELCOME BACK"}</p>
          <h2>{isSignup ? "Create your account." : "Sign in to your
workspace."}</h2>
          <p className="auth-subtitle">{isSignup ? "Set up your space for clearer sales decisions." : "Your sales picture, ready when you are."}</p>

          <div className="mode-switch" role="tablist" aria-label="Account access">
            <button type="button" role="tab" aria-selected={!isSignup} className={!isSignup ? "active" : ""} onClick={() => switchMode("login")}>Sign in</button>
            <button type="button" role="tab" aria-selected={isSignup} className={isSignup ? "active" : ""} onClick={() => switchMode("signup")}>Create account</button>
          </div>

          <form onSubmit={handleSubmit} noValidate>
            {isSignup && (
              <label className="field">
                <span>Your name</span>
                <div className="input-wrap">
                  <Users size={17} />
                  <input autoComplete="name" value={name} onChange={(event) => setName(event.target.value)} placeholder="Aarush Nayak" />
                </div>
              </label>
            )}
            <label className="field">
              <span>Email address</span>
              <div className="input-wrap">
                <Mail size={17} />
                <input type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} placeholder="you@company.com" />
              </div>
            </label>
            <label className="field">
              <span>Password</span>
              <div className="input-wrap">
                <LockKeyhole size={17} />
                <input type={showPassword ? "text" : "password"} autoComplete={isSignup ? "new-password" : "current-password"} value={password} onChange={(event) => setPassword(event.target.value)} placeholder="Enter your password" />
                <button className="visibility-button" type="button" aria-label={showPassword ? "Hide password" : "Show password"} onClick={() => setShowPassword(!showPassword)}>
                  {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
                </button>
              </div>
            </label>
            {!isSignup && <div className="form-meta"><label className="remember"><input type="checkbox" /> <span>Remember me</span></label><button type="button" className="text-button" onClick={() => setNotice("Password recovery will be available after the authentication service is connected.")}>Forgot password?</button></div>}
            <button className="submit-button" type="submit">{isSignup ? "Create workspace" : "Sign in"} <ArrowRight size={17} /></button>
            {notice && <p className="notice" role="status">{notice}</p>}
          </form>

          <div className="auth-divider"><span>YOUR DATA. YOUR SPACE.</span></div>
          <p className="privacy-note"><ShieldCheck size={16} /> Authentication will be handled by a verified identity service in the backend phase. This preview does not collect or transmit credentials.</p>
        </div>

        <footer className="auth-footer">
          <span>© 2026 SalesNex</span>
          <span>Sales analytics by Aarush Nayak</span>
        </footer>
      </section>
    </main>
  );
}
