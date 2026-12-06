import { useEffect, useState } from "react";
import {
  ArrowRight, BarChart3, Eye, EyeOff, LockKeyhole, Mail,
  ShieldCheck, Sparkles, TrendingUp, Users, Upload, LogOut
} from "lucide-react";

const API = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

function App() {
  const [mode, setMode] = useState("login");
  const [user, setUser] = useState(null);
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState("");
  const [uploading, setUploading] = useState(false);

  async function loadWorkspace() {
    try {
      const response = await fetch(`${API}/api/me`, { credentials: "include" });
      if (!response.ok) {
        setUser(null);
        return;
      }
      const profile = await response.json();
      setUser(profile);
      const metrics = await fetch(`${API}/api/sales/summary`, { credentials: "include" });
      if (metrics.ok) setSummary(await metrics.json());
    } catch {
      setNotice("Cannot reach the API yet. Check the backend URL and deployment settings.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { loadWorkspace(); }, []);

  function startLogin() {
    window.location.assign(`${API}/auth/login`);
  }

  async function uploadFile(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setNotice("");
    const form = new FormData();
    form.append("file", file);
    try {
      const response = await fetch(`${API}/api/sales/upload`, {
        method: "POST", body: form, credentials: "include"
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || "Upload failed.");
      setNotice(`Imported ${result.imported_rows} sales rows successfully.`);
      await loadWorkspace();
    } catch (error) {
      setNotice(error.message || "Upload failed. Please try again.");
    } finally {
      setUploading(false);
      event.target.value = "";
    }
  }

  async function logout() {
    await fetch(`${API}/auth/logout`, { method: "POST", credentials: "include" });
    setUser(null);
    setSummary(null);
    setNotice("");
  }

  const money = (value) => new Intl.NumberFormat("en-IN", {
    style: "currency", currency: "INR", maximumFractionDigits: 0
  }).format(value || 0);

  if (loading) return <main className="loading-screen"><div className="brand"><span className="brand-mark"><BarChart3 size={21}/></span>sales<span className="brand-accent">nex</span></div><p>Preparing your workspace…</p></main>;

  if (user) return (
    <main className="workspace-shell">
      <header className="workspace-header">
        <div className="brand dark-brand"><span className="brand-mark"><BarChart3 size={21}/></span><span>sales<span className="brand-accent">nex</span></span><span className="brand-tag">ANALYTICS</span></div>
        <div className="profile"><span className="avatar">{(user.user?.name || user.user?.email || "U").slice(0,1).toUpperCase()}</span><span>{user.user?.name || user.user?.email}</span><button className="icon-button" onClick={logout} aria-label="Sign out"><LogOut size={17}/></button></div>
      </header>
      <section className="workspace-main">
        <div className="workspace-title"><div><p className="eyebrow dark-eyebrow">YOUR PRIVATE WORKSPACE</p><h1>Sales overview</h1><p>Welcome back. Here’s how your business is doing.</p></div><label className="upload-button"><Upload size={16}/>{uploading ? "Uploading…" : "Upload CSV"}<input type="file" accept=".csv,text/csv" onChange={uploadFile} disabled={uploading}/></label></div>
        <div className="workspace-grid">
          <article className="workspace-stat"><span>Total revenue</span><strong>{money(summary?.total_sales)}</strong><small><TrendingUp size={13}/> From your imported sales</small></article>
          <article className="workspace-stat"><span>Total profit</span><strong>{money(summary?.total_profit)}</strong><small>Profit across your orders</small></article>
          <article className="workspace-stat"><span>Orders</span><strong>{(summary?.orders || 0).toLocaleString("en-IN")}</strong><small>Unique order IDs</small></article>
          <article className="workspace-stat"><span>Average order value</span><strong>{money(summary?.average_order_value)}</strong><small>Revenue per order</small></article>
        </div>
        <section className="empty-state"><div className="welcome-icon"><BarChart3 size={22}/></div><h2>Your numbers, your workspace.</h2><p>Upload your sales CSV to populate your private dashboard. Your records are scoped to your signed-in account.</p><label className="upload-button secondary-upload"><Upload size={16}/>Choose sales CSV<input type="file" accept=".csv,text/csv" onChange={uploadFile} disabled={uploading}/></label></section>
        {notice && <p className="notice" role="status">{notice}</p>}
      </section>
    </main>
  );

  return (
    <main className="shell">
      <section className="story-panel" aria-label="SalesNex introduction">
        <div className="brand"><span className="brand-mark"><BarChart3 size={21}/></span><span>sales<span className="brand-accent">nex</span></span><span className="brand-tag">ANALYTICS</span></div>
        <div className="story-copy">
          <div className="eyebrow"><Sparkles size={14}/> CLARITY FOR EVERY SALE</div>
          <h1>Make every<br/><span>number count.</span></h1>
          <p className="story-lead">One calm, powerful place to understand your revenue, customers, and business momentum.</p>
          <div className="preview-card"><div className="preview-top"><div><span className="muted-label">OVERVIEW PREVIEW</span><h2>Business at a glance</h2></div><span className="live-dot">Sample</span></div><div className="metric-grid"><div className="metric"><span>Total revenue</span><strong>₹2,48,560</strong><small><TrendingUp size={13}/> Illustrative value</small></div><div className="metric"><span>Orders</span><strong>1,248</strong><small><BarChart3 size={13}/> Illustrative value</small></div></div><div className="chart" aria-label="Illustrative revenue trend">{[32,45,38,58,50,72,62,88,68,96,78,100].map((height,index)=><span key={index} style={{height:`${height}%`}}/>)}</div><div className="chart-foot"><span>JAN</span><span>FEB</span><span>MAR</span><span>APR</span><span>MAY</span><span>JUN</span></div></div>
        </div>
        <div className="story-footer"><span><ShieldCheck size={15}/> Private workspaces powered by verified sign-in</span><span>BUILT FOR BETTER DECISIONS</span></div>
      </section>
      <section className="auth-panel" aria-label="Account access">
        <div className="auth-topline"><span className="secure-label"><LockKeyhole size={14}/> SECURE WORKSPACE ACCESS</span><span className="step-label">01 <i/> 02</span></div>
        <div className="auth-content">
          <div className="welcome-icon"><Users size={22}/></div>
          <p className="eyebrow dark-eyebrow">{mode === "signup" ? "START YOUR WORKSPACE" : "WELCOME TO SALESNEX"}</p>
          <h2>{mode === "signup" ? "Create your workspace." : "Sign in to your\nworkspace."}</h2>
          <p className="auth-subtitle">Use your Google account for secure sign-in. Your personal workspace is provisioned automatically on first login.</p>
          <div className="mode-switch" role="tablist" aria-label="Account access"><button type="button" role="tab" aria-selected={mode === "login"} className={mode === "login" ? "active" : ""} onClick={() => setMode("login")}>Sign in</button><button type="button" role="tab" aria-selected={mode === "signup"} className={mode === "signup" ? "active" : ""} onClick={() => setMode("signup")}>Create account</button></div>
          <button className="submit-button google-button" type="button" onClick={startLogin}><Mail size={17}/> Continue with Google <ArrowRight size={17}/></button>
          <div className="auth-divider"><span>VERIFIED IDENTITY</span></div>
          <p className="privacy-note"><ShieldCheck size={16}/> Passwords are handled by Google. SalesNex stores a verified identity reference and keeps workspace data server-side.</p>
          {notice && <p className="notice" role="status">{notice}</p>}
        </div>
        <footer className="auth-footer"><span>© 2026 SalesNex</span><span>Sales analytics by Aarush Nayak</span></footer>
      </section>
    </main>
  );
}

export default App;
