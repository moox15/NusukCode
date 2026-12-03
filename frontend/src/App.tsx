import { useEffect, useState } from "react";
import { ArrowRight, Copy, ShieldCheck, Sparkles, LayoutDashboard, LogOut, RefreshCw, Check, X, Flag, LockKeyhole } from "lucide-react";

type Code = { id: number; code: string; shown_count: number; copy_count: number; report_count?: number; status?: string; created_at?: string };
type Report = { id: number; code_id: number; code: string; reason: string; status: string; created_at: string };
type Stats = { total_codes: number; pending_codes: number; active_codes: number; rejected_codes: number; open_reports: number; total_copies: number; total_views: number };
const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000/api/v1";
let fallbackVisitorId = "";
function getVisitorId() {
  try {
    let id = localStorage.getItem("nusukcode_visitor");
    if (!id) {
      id = typeof crypto !== "undefined" && "randomUUID" in crypto
        ? crypto.randomUUID()
        : `visitor-${Math.random().toString(36).slice(2)}-${Date.now()}`;
      localStorage.setItem("nusukcode_visitor", id);
    }
    return id;
  } catch {
    if (!fallbackVisitorId) fallbackVisitorId = `visitor-${Math.random().toString(36).slice(2)}`;
    return fallbackVisitorId;
  }
}

export default function App() {
  const [view, setView] = useState<"home" | "admin">("home");
  const [code, setCode] = useState<Code | null>(null);
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState("Your next code is one click away.");
  const [adminKey, setAdminKey] = useState("");
  const [authenticated, setAuthenticated] = useState(false);
  const [stats, setStats] = useState<Stats | null>(null);
  const [pending, setPending] = useState<Code[]>([]);
  const [reports, setReports] = useState<Report[]>([]);
  const [adminError, setAdminError] = useState("");
  const [adminBusy, setAdminBusy] = useState(false);
  const [submissionText, setSubmissionText] = useState("");
  const [submissionBusy, setSubmissionBusy] = useState(false);
  const [submissionMessage, setSubmissionMessage] = useState("");
  const [reportReason, setReportReason] = useState("Code does not work");
  const [reportMessage, setReportMessage] = useState("");
  const [reportBusy, setReportBusy] = useState(false);


  async function nextCode() {
    setLoading(true);
    try {
      const response = await fetch(`${API}/codes/rotate`, { headers: { "X-Visitor-ID": getVisitorId() } });
      if (!response.ok) throw new Error("API request failed");
      const data = await response.json();
      setCode(data);
      setNotice(data ? "A fresh pick from the community." : "No approved codes yet. Check back soon.");
    } catch { setNotice("Connect the API to start discovering codes."); }
    finally { setLoading(false); }
  }

  async function copyCode() {
    if (!code) return;
    try {
      await navigator.clipboard.writeText(code.code);
      try { await fetch(`${API}/codes/${code.id}/copy`, { method: "POST", headers: { "X-Visitor-ID": getVisitorId() } }); } catch { /* analytics is best effort */ }
      setNotice("Copied! Good luck with your code.");
    } catch { setNotice("Clipboard access is unavailable in this browser."); }
  }



  async function reportCurrentCode() {
    if (!code) return;
    setReportBusy(true);
    setReportMessage("");
    try {
      const response = await fetch(`${API}/codes/${code.id}/reports`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Visitor-ID": getVisitorId() },
        body: JSON.stringify({ reason: reportReason })
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "Could not submit report.");
      setReportMessage("Thanks. Your report has been sent for review.");
    } catch (error) {
      setReportMessage(error instanceof Error ? error.message : "Report failed.");
    } finally { setReportBusy(false); }
  }

  async function submitCodes(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmissionBusy(true);
    setSubmissionMessage("");
    try {
      const response = await fetch(`${API}/codes/bulk`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: submissionText })
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "Could not submit codes.");
      setSubmissionMessage(`Found ${data.found} · Submitted ${data.accepted} for review · Duplicates ${data.duplicates} · Invalid ${data.invalid}`);
      setSubmissionText("");
    } catch (error) {
      setSubmissionMessage(error instanceof Error ? error.message : "Submission failed.");
    } finally { setSubmissionBusy(false); }
  }

  async function adminRequest(path: string, init: RequestInit = {}) {
    const response = await fetch(`${API}/admin${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${adminKey}`, ...(init.headers || {}) }
    });
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      throw new Error(body.detail || `Admin request failed (${response.status})`);
    }
    return response.json();
  }

  async function loadAdmin() {
    setAdminBusy(true);
    setAdminError("");
    try {
      const [s, p, r] = await Promise.all([
        adminRequest("/stats"), adminRequest("/codes/pending"), adminRequest("/reports")
      ]);
      setStats(s); setPending(p); setReports(r); setAuthenticated(true);
    } catch (error) {
      setAuthenticated(false);
      setAdminError(error instanceof Error ? error.message : "Could not load admin data.");
    } finally { setAdminBusy(false); }
  }

  async function changeCodeStatus(id: number, status: "active" | "rejected" | "disabled") {
    try {
      await adminRequest(`/codes/${id}/status`, { method: "PATCH", body: JSON.stringify({ status }) });
      await loadAdmin();
    } catch (error) { setAdminError(error instanceof Error ? error.message : "Action failed."); }
  }

  async function changeReportStatus(id: number, status: "reviewed" | "dismissed") {
    try {
      await adminRequest(`/reports/${id}/status`, { method: "PATCH", body: JSON.stringify({ status }) });
      await loadAdmin();
    } catch (error) { setAdminError(error instanceof Error ? error.message : "Action failed."); }
  }

  function logoutAdmin() {
    setAuthenticated(false); setAdminKey(""); setStats(null); setPending([]); setReports([]);
  }

  useEffect(() => { void nextCode(); }, []);

  return <main className="page">
    <nav className="nav">
      <a className="brand" href="#" onClick={(event) => { event.preventDefault(); setView("home"); }}><span className="brand-mark">N</span>Nusuk<span>Code</span></a>
      <div className="nav-actions">
        <span className="nav-tag"><span className="dot" /> COMMUNITY CODES</span>
        <button className={`nav-switch ${view === "admin" ? "selected" : ""}`} onClick={() => setView(view === "home" ? "admin" : "home")}>
          {view === "home" ? <><LayoutDashboard size={15} /> Admin</> : <>Public site <ArrowRight size={15} /></>}
        </button>
      </div>
    </nav>

    {view === "home" ? <section className="hero">
      <div className="eyebrow"><Sparkles size={15} /> SHARE · DISCOVER · HELP EACH OTHER</div>
      <h1>Good codes.<br /><em>Good community.</em></h1>
      <p className="intro">Discover community-shared NG codes, contribute yours, and help keep the list useful for everyone.</p>
      <form className="submit-card" onSubmit={submitCodes}>
        <div className="submit-heading"><div><h3>Share your codes</h3><p>Paste one code or a whole message. We’ll extract NG codes automatically.</p></div><span className="submit-icon"><Sparkles size={18} /></span></div>
        <textarea value={submissionText} onChange={(event) => setSubmissionText(event.target.value)} placeholder={"Paste text here...\nExample: My code is NG-Ab12Cd34"} maxLength={10000} required />
        <div className="submit-bottom"><small>Each code is checked for format and duplicates, then sent for admin review.</small><button className="primary" disabled={submissionBusy || !submissionText.trim()}>{submissionBusy ? "Submitting..." : "Submit codes"} <ArrowRight size={15} /></button></div>
        {submissionMessage && <p className="submit-message" role="status">{submissionMessage}</p>}
      </form>
      <div className="code-card">
        <div className="card-top"><span>YOUR FEATURED CODE</span><span className="live"><span className="dot" /> COMMUNITY PICK</span></div>
        <div className="code-value">{code?.code || "NG-••••••••"}</div>
        <p className="notice">{notice}</p>
        <div className="actions">
          <button className="primary" onClick={copyCode} disabled={!code}><Copy size={17} /> Copy code</button>
          <button className="secondary" onClick={nextCode} disabled={loading}>{loading ? "Loading..." : "Next code"} <ArrowRight size={17} /></button>
        </div>
        <div className="card-foot"><span><ShieldCheck size={15} /> Community reviewed</span><span>{code ? `${code.shown_count} views` : "Fair rotation"}</span></div>
      </div>
      <form className="report-card" onSubmit={(event) => { event.preventDefault(); void reportCurrentCode(); }}>
        <div className="report-copy"><Flag size={17} /><div><strong>Something wrong with this code?</strong><span>Let us know so the team can review it.</span></div></div>
        <div className="report-controls">
          <select value={reportReason} onChange={(event) => setReportReason(event.target.value)}>
            <option>Code does not work</option>
            <option>Code has expired</option>
            <option>Incorrect or misleading code</option>
            <option>Other issue</option>
          </select>
          <button className="report-button" disabled={!code || reportBusy}>{reportBusy ? "Sending..." : "Report code"}</button>
        </div>
        {reportMessage && <p className="report-message" role="status">{reportMessage}</p>}
      </form>
      <div className="trust"><span><ShieldCheck size={17} /> Fair rotation</span><span><Sparkles size={17} /> Community powered</span><span>Olive & cream, made simple</span></div>
    </section> : <section className="admin-shell">
      <div className="admin-heading">
        <div><div className="eyebrow"><LockKeyhole size={14} /> PRIVATE WORKSPACE</div><h2>Admin <em>Dashboard</em></h2><p>Review submissions, handle reports, and monitor the community.</p></div>
        {authenticated && <button className="secondary logout" onClick={logoutAdmin}><LogOut size={15} /> Sign out</button>}
      </div>

      {!authenticated ? <form className="login-card" onSubmit={(event) => { event.preventDefault(); void loadAdmin(); }}>
        <div className="login-icon"><LockKeyhole size={22} /></div><h3>Admin access</h3>
        <p>Enter your server-configured admin API key to continue.</p>
        <label htmlFor="admin-key">ADMIN API KEY</label>
        <input id="admin-key" type="password" value={adminKey} onChange={(event) => setAdminKey(event.target.value)} placeholder="Paste your admin key" autoComplete="off" required />
        <button className="primary full" disabled={adminBusy || !adminKey.trim()}>{adminBusy ? "Connecting..." : "Open dashboard"} <ArrowRight size={16} /></button>
        {adminError && <p className="error-text">{adminError}</p>}
      </form> : <>
        <div className="admin-toolbar"><span className="connected"><span className="dot" /> Connected to API</span><button className="secondary refresh" onClick={() => void loadAdmin()} disabled={adminBusy}><RefreshCw size={15} /> Refresh</button></div>
        {adminError && <p className="error-text">{adminError}</p>}
        {stats && <div className="stats-grid">
          <Stat label="Total codes" value={stats.total_codes} />
          <Stat label="Pending review" value={stats.pending_codes} />
          <Stat label="Active codes" value={stats.active_codes} />
          <Stat label="Open reports" value={stats.open_reports} />
          <Stat label="Total views" value={stats.total_views} />
          <Stat label="Copies" value={stats.total_copies} />
        </div>}
        <section className="admin-section">
          <div className="section-title"><div><h3>Pending submissions</h3><p>Approve only after checking the submitted code.</p></div><span className="count-pill">{pending.length}</span></div>
          {pending.length === 0 ? <div className="empty-state">No pending submissions right now.</div> : <div className="admin-list">{pending.map(item => <article className="admin-row" key={item.id}>
            <div className="row-main"><strong>{item.code}</strong><small>Submitted {item.created_at ? new Date(item.created_at).toLocaleDateString() : "recently"} · ID #{item.id}</small></div>
            <div className="row-actions"><button className="approve" onClick={() => void changeCodeStatus(item.id, "active")} title="Approve"><Check size={16} /> Approve</button><button className="reject" onClick={() => void changeCodeStatus(item.id, "rejected")} title="Reject"><X size={16} /> Reject</button></div>
          </article>)}</div>}
        </section>
        <section className="admin-section">
          <div className="section-title"><div><h3>Open reports</h3><p>Review community reports before taking action.</p></div><span className="count-pill">{reports.length}</span></div>
          {reports.length === 0 ? <div className="empty-state">No open reports.</div> : <div className="admin-list">{reports.map(report => <article className="admin-row" key={report.id}>
            <div className="row-main"><strong><Flag size={14} /> {report.code}</strong><small>{report.reason} · Code #{report.code_id}</small></div>
            <div className="row-actions"><button className="secondary small-action" onClick={() => void changeReportStatus(report.id, "reviewed")}>Reviewed</button><button className="reject" onClick={() => void changeReportStatus(report.id, "dismissed")}>Dismiss</button></div>
          </article>)}</div>}
        </section>
      </>}
    </section>}
    <footer>© {new Date().getFullYear()} NusukCode <span>Built for the community.</span></footer>
  </main>;
}

function Stat({ label, value }: { label: string; value: number }) {
  return <article className="stat-card"><span>{label}</span><strong>{value.toLocaleString()}</strong></article>;
}
