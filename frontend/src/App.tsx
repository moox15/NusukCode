import { useEffect, useState } from "react";
import { ArrowRight, Copy, ShieldCheck, Sparkles } from "lucide-react";

type Code = { id: number; code: string; shown_count: number; copy_count: number };
const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000/api/v1";

export default function App() {
  const [code, setCode] = useState<Code | null>(null);
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState("Your next code is one click away.");

  async function nextCode() {
    setLoading(true);
    try {
      const response = await fetch(`${API}/codes/rotate`);
      if (!response.ok) throw new Error("API request failed");
      const data = await response.json();
      setCode(data);
      setNotice(data ? "A fresh pick from the community." : "No approved codes yet. Check back soon.");
    } catch {
      setNotice("Connect the API to start discovering codes.");
    } finally { setLoading(false); }
  }

  async function copyCode() {
    if (!code) return;
    await navigator.clipboard.writeText(code.code);
    try { await fetch(`${API}/codes/${code.id}/copy`, { method: "POST" }); } catch { /* best effort analytics */ }
    setNotice("Copied! Good luck with your code.");
  }

  useEffect(() => { void nextCode(); }, []);

  return <main className="page">
    <nav className="nav"><a className="brand" href="#"><span className="brand-mark">N</span>Nusuk<span>Code</span></a><span className="nav-tag"><span className="dot" /> COMMUNITY CODES</span></nav>
    <section className="hero">
      <div className="eyebrow"><Sparkles size={15} /> SHARE · DISCOVER · HELP EACH OTHER</div>
      <h1>Good codes.<br /><em>Good community.</em></h1>
      <p className="intro">Discover community-shared NG codes, contribute yours, and help keep the list useful for everyone.</p>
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
      <div className="trust"><span><ShieldCheck size={17} /> Fair rotation</span><span><Sparkles size={17} /> Community powered</span><span>Olive & cream, made simple</span></div>
    </section>
    <footer>© {new Date().getFullYear()} NusukCode <span>Built for the community.</span></footer>
  </main>;
}
