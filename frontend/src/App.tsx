import { useEffect, useState } from "react";
import { ArrowRight, Copy, ShieldCheck, Sparkles, LayoutDashboard, LogOut, RefreshCw, Check, X, Flag, LockKeyhole } from "lucide-react";

type Code = { id: number; code: string; shown_count: number; copy_count: number; report_count?: number; status?: string; created_at?: string };
type Report = { id: number; code_id: number; code: string; reason: string; status: string; created_at: string };
type Stats = { total_codes: number; pending_codes: number; active_codes: number; rejected_codes: number; open_reports: number; total_copies: number; total_views: number };
const API = import.meta.env.VITE_API_URL || "/api/v1";
let fallbackVisitorId = "";
function getVisitorId() {
  try {
    let id = localStorage.getItem("nusukcode_visitor");
    if (!id) {
      id = typeof crypto !== "undefined" && "randomUUID" in crypto ? crypto.randomUUID() : `visitor-${Math.random().toString(36).slice(2)}-${Date.now()}`;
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
  const [codes, setCodes] = useState<Code[]>([]);
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState("الكود التالي في انتظارك.");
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
  const [reportReason, setReportReason] = useState("الكود لا يعمل");
  const [reportMessage, setReportMessage] = useState("");
  const [reportBusy, setReportBusy] = useState(false);

  async function loadCodes() {
    const response = await fetch(`${API}/codes`);
    if (!response.ok) throw new Error("تعذر تحميل الأكواد");
    const data: Code[] = await response.json();
    setCodes(data);
    return data;
  }

  async function nextCode() {
    setLoading(true);
    try {
      const response = await fetch(`${API}/codes/rotate`, { headers: { "X-Visitor-ID": getVisitorId() } });
      if (!response.ok) throw new Error("API request failed");
      const data = await response.json();
      setCode(data);
      setNotice(data ? "كود من مجتمع نسك كود." : "لا توجد أكواد متاحة حاليًا. كن أول من يشارك!");
      await loadCodes();
    } catch { setNotice("تعذر الاتصال بالخادم. حاول مرة أخرى."); }
    finally { setLoading(false); }
  }

  async function copyOne(item: Code) {
    try {
      await navigator.clipboard.writeText(item.code);
      try { await fetch(`${API}/codes/${item.id}/copy`, { method: "POST", headers: { "X-Visitor-ID": getVisitorId() } }); } catch { /* analytics is best effort */ }
      setNotice("تم نسخ الكود بنجاح!");
      setCodes(current => current.map(c => c.id === item.id ? { ...c, copy_count: c.copy_count + 1 } : c));
    } catch { setNotice("تعذر النسخ من المتصفح."); }
  }

  async function reportCurrentCode() {
    if (!code) return;
    setReportBusy(true); setReportMessage("");
    try {
      const response = await fetch(`${API}/codes/${code.id}/reports`, {
        method: "POST", headers: { "Content-Type": "application/json", "X-Visitor-ID": getVisitorId() },
        body: JSON.stringify({ reason: reportReason })
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "تعذر إرسال البلاغ");
      setReportMessage("شكرًا لك، تم إرسال البلاغ.");
    } catch (error) { setReportMessage(error instanceof Error ? error.message : "فشل إرسال البلاغ."); }
    finally { setReportBusy(false); }
  }

  async function submitCodes(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSubmissionBusy(true); setSubmissionMessage("");
    try {
      const response = await fetch(`${API}/codes/bulk`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: submissionText })
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "تعذر إضافة الأكواد");
      setSubmissionMessage(`تم العثور على ${data.found} · أُضيف مباشرة ${data.accepted} · مكرر ${data.duplicates} · غير صالح ${data.invalid}`);
      setSubmissionText("");
      await loadCodes();
      if (!code) await nextCode();
    } catch (error) { setSubmissionMessage(error instanceof Error ? error.message : "فشلت الإضافة."); }
    finally { setSubmissionBusy(false); }
  }

  async function adminRequest(path: string, init: RequestInit = {}) {
    const response = await fetch(`${API}/admin${path}`, {
      ...init, headers: { "Content-Type": "application/json", Authorization: `Bearer ${adminKey}`, ...(init.headers || {}) }
    });
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      throw new Error(body.detail || `فشل طلب الإدارة (${response.status})`);
    }
    return response.json();
  }

  async function loadAdmin() {
    setAdminBusy(true); setAdminError("");
    try {
      const [s, p, r] = await Promise.all([adminRequest("/stats"), adminRequest("/codes/pending"), adminRequest("/reports")]);
      setStats(s); setPending(p); setReports(r); setAuthenticated(true);
    } catch (error) { setAuthenticated(false); setAdminError(error instanceof Error ? error.message : "تعذر تحميل لوحة الإدارة."); }
    finally { setAdminBusy(false); }
  }

  async function changeCodeStatus(id: number, status: "active" | "rejected" | "disabled") {
    try { await adminRequest(`/codes/${id}/status`, { method: "PATCH", body: JSON.stringify({ status }) }); await loadAdmin(); }
    catch (error) { setAdminError(error instanceof Error ? error.message : "فشل تنفيذ الإجراء."); }
  }

  async function changeReportStatus(id: number, status: "reviewed" | "dismissed") {
    try { await adminRequest(`/reports/${id}/status`, { method: "PATCH", body: JSON.stringify({ status }) }); await loadAdmin(); }
    catch (error) { setAdminError(error instanceof Error ? error.message : "فشل تنفيذ الإجراء."); }
  }

  function logoutAdmin() { setAuthenticated(false); setAdminKey(""); setStats(null); setPending([]); setReports([]); }

  useEffect(() => { void nextCode(); }, []);

  return <main className="page" dir="rtl" lang="ar">
    <nav className="nav">
      <a className="brand" href="#" onClick={event => { event.preventDefault(); setView("home"); }}><span className="brand-mark">N</span>Nusuk<span>Code</span></a>
      <div className="nav-actions">
        <span className="nav-tag"><span className="dot" /> أكواد المجتمع</span>
        <button className={`nav-switch ${view === "admin" ? "selected" : ""}`} onClick={() => setView(view === "home" ? "admin" : "home")}>
          {view === "home" ? <><LayoutDashboard size={15} /> لوحة الإدارة</> : <>الموقع <ArrowRight size={15} /></>}
        </button>
      </div>
    </nav>

    {view === "home" ? <section className="hero">
      <div className="eyebrow"><Sparkles size={15} /> شارك · اكتشف · ساعد المجتمع</div>
      <h1>أكواد مفيدة.<br /><em>مجتمع أقوى.</em></h1>
      <p className="intro">اكتشف أكواد NG التي يشاركها المجتمع، وأضف أكوادك ليستفيد منها الجميع.</p>

      <form className="submit-card" onSubmit={submitCodes}>
        <div className="submit-heading"><div><h3>شارك أكوادك</h3><p>الصق كودًا واحدًا أو رسالة كاملة، وسنستخرج الأكواد تلقائيًا.</p></div><span className="submit-icon"><Sparkles size={18} /></span></div>
        <textarea value={submissionText} onChange={event => setSubmissionText(event.target.value)} placeholder={"الصق النص هنا...\nمثال: NG-Ab12Cd34"} maxLength={10000} required />
        <div className="submit-bottom"><small>تتم مراجعة التنسيق والتكرار تلقائيًا، وتظهر الأكواد المقبولة فورًا للجميع.</small><button className="primary" disabled={submissionBusy || !submissionText.trim()}>{submissionBusy ? "جارٍ الإضافة..." : "أضف الأكواد"} <ArrowRight size={15} /></button></div>
        {submissionMessage && <p className="submit-message" role="status">{submissionMessage}</p>}
      </form>

      <div className="section-title public-list-title"><div><h3>الأكواد المتاحة</h3><p>انسخ أي كود متاح واستخدمه.</p></div><button className="secondary refresh" onClick={() => void loadCodes()}><RefreshCw size={15} /> تحديث</button></div>
      {codes.length === 0 ? <div className="empty-state">لا توجد أكواد منشورة حتى الآن. شارك أول كود!</div> :
        <div className="public-codes">{codes.map(item => <article className="public-code" key={item.id}>
          <div><strong>{item.code}</strong><small>{item.copy_count} عملية نسخ</small></div>
          <button className="primary" onClick={() => void copyOne(item)}><Copy size={16} /> نسخ</button>
        </article>)}</div>}

      <div className="code-card">
        <div className="card-top"><span>كود مقترح لك</span><span className="live"><span className="dot" /> اختيار المجتمع</span></div>
        <div className="code-value">{code?.code || "NG-••••••••"}</div>
        <p className="notice">{notice}</p>
        <div className="actions">
          <button className="primary" onClick={() => code && void copyOne(code)} disabled={!code}><Copy size={17} /> نسخ الكود</button>
          <button className="secondary" onClick={nextCode} disabled={loading}>{loading ? "جارٍ التحميل..." : "كود آخر"} <ArrowRight size={17} /></button>
        </div>
        <div className="card-foot"><span><ShieldCheck size={15} /> أكواد يشاركها المجتمع</span><span>{code ? `${code.shown_count} مشاهدة` : "اختيار عادل"}</span></div>
      </div>

      <form className="report-card" onSubmit={event => { event.preventDefault(); void reportCurrentCode(); }}>
        <div className="report-copy"><Flag size={17} /><div><strong>الكود لا يعمل؟</strong><span>أخبرنا لمتابعة المشكلة.</span></div></div>
        <div className="report-controls">
          <select value={reportReason} onChange={event => setReportReason(event.target.value)}>
            <option>الكود لا يعمل</option><option>انتهت صلاحية الكود</option><option>الكود غير صحيح أو مضلل</option><option>مشكلة أخرى</option>
          </select>
          <button className="report-button" disabled={!code || reportBusy}>{reportBusy ? "جارٍ الإرسال..." : "إبلاغ عن الكود"}</button>
        </div>
        {reportMessage && <p className="report-message" role="status">{reportMessage}</p>}
      </form>
      <div className="trust"><span><ShieldCheck size={17} /> توزيع عادل</span><span><Sparkles size={17} /> بمشاركة المجتمع</span><span>تصميم بسيط بألوان الزيتوني والكريمي</span></div>
    </section> : <section className="admin-shell">
      <div className="admin-heading">
        <div><div className="eyebrow"><LockKeyhole size={14} /> مساحة خاصة</div><h2>لوحة <em>الإدارة</em></h2><p>تابع الأكواد والبلاغات وإحصائيات المجتمع.</p></div>
        {authenticated && <button className="secondary logout" onClick={logoutAdmin}><LogOut size={15} /> تسجيل الخروج</button>}
      </div>
      {!authenticated ? <form className="login-card" onSubmit={event => { event.preventDefault(); void loadAdmin(); }}>
        <div className="login-icon"><LockKeyhole size={22} /></div><h3>دخول المسؤول</h3>
        <p>أدخل مفتاح الإدارة المحفوظ في إعدادات الخادم.</p>
        <label htmlFor="admin-key">مفتاح الإدارة</label>
        <input id="admin-key" type="password" value={adminKey} onChange={event => setAdminKey(event.target.value)} placeholder="أدخل مفتاح الإدارة" autoComplete="off" required />
        <button className="primary full" disabled={adminBusy || !adminKey.trim()}>{adminBusy ? "جارٍ الاتصال..." : "فتح لوحة الإدارة"} <ArrowRight size={16} /></button>
        {adminError && <p className="error-text">{adminError}</p>}
      </form> : <>
        <div className="admin-toolbar"><span className="connected"><span className="dot" /> متصل بالخادم</span><button className="secondary refresh" onClick={() => void loadAdmin()} disabled={adminBusy}><RefreshCw size={15} /> تحديث</button></div>
        {adminError && <p className="error-text">{adminError}</p>}
        {stats && <div className="stats-grid">
          <Stat label="إجمالي الأكواد" value={stats.total_codes} /><Stat label="بانتظار المراجعة" value={stats.pending_codes} />
          <Stat label="الأكواد النشطة" value={stats.active_codes} /><Stat label="البلاغات المفتوحة" value={stats.open_reports} />
          <Stat label="المشاهدات" value={stats.total_views} /><Stat label="مرات النسخ" value={stats.total_copies} />
        </div>}
        <section className="admin-section">
          <div className="section-title"><div><h3>أكواد قديمة بانتظار المراجعة</h3><p>هذه أكواد أُضيفت قبل إلغاء المراجعة.</p></div><span className="count-pill">{pending.length}</span></div>
          {pending.length === 0 ? <div className="empty-state">لا توجد أكواد قديمة معلقة.</div> : <div className="admin-list">{pending.map(item => <article className="admin-row" key={item.id}>
            <div className="row-main"><strong>{item.code}</strong><small>رقم #{item.id}</small></div>
            <div className="row-actions"><button className="approve" onClick={() => void changeCodeStatus(item.id, "active")}><Check size={16} /> نشر</button><button className="reject" onClick={() => void changeCodeStatus(item.id, "rejected")}><X size={16} /> رفض</button></div>
          </article>)}</div>}
        </section>
        <section className="admin-section">
          <div className="section-title"><div><h3>البلاغات المفتوحة</h3><p>راجع بلاغات المستخدمين.</p></div><span className="count-pill">{reports.length}</span></div>
          {reports.length === 0 ? <div className="empty-state">لا توجد بلاغات مفتوحة.</div> : <div className="admin-list">{reports.map(report => <article className="admin-row" key={report.id}>
            <div className="row-main"><strong><Flag size={14} /> {report.code}</strong><small>{report.reason} · كود #{report.code_id}</small></div>
            <div className="row-actions"><button className="secondary small-action" onClick={() => void changeReportStatus(report.id, "reviewed")}>تمت المراجعة</button><button className="reject" onClick={() => void changeReportStatus(report.id, "dismissed")}>تجاهل</button></div>
          </article>)}</div>}
        </section>
      </>}
    </section>}
    <footer>© {new Date().getFullYear()} NusukCode <span>مجتمع لمشاركة الأكواد</span></footer>
  </main>;
}

function Stat({ label, value }: { label: string; value: number }) {
  return <article className="stat-card"><span>{label}</span><strong>{value.toLocaleString("ar-EG")}</strong></article>;
}
