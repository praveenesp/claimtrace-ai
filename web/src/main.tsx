import { useEffect, useState, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

type Case = {id: string; payer: string; reason: string; description: string};
type Policy = {id: string; title: string; text: string};
type Analysis = {outcome: string; evidence: Policy[]};
type Review = {id: number; disposition: string; note: string; reviewer: string; created_at: string};

function App() {
  const [demo, setDemo] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/config", {signal: controller.signal})
      .then(response => response.json())
      .then((config: {demo: boolean}) => setDemo(config.demo))
      .catch(() => undefined);
    return () => controller.abort();
  }, []);
  const [auth, setAuth] = useState("");
  const [role, setRole] = useState("");
  const [cases, setCases] = useState<Case[]>([]);
  const [selected, setSelected] = useState<Case>();
  const [analysis, setAnalysis] = useState<Analysis>();
  const [reviews, setReviews] = useState<Review[]>([]);
  const [policies, setPolicies] = useState<Policy[]>();
  const [searchOpen, setSearchOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function api<T>(path: string, options: RequestInit = {}, token = auth): Promise<T> {
    const response = await fetch("/api" + path, {
      ...options,
      headers: {"Authorization": "Basic " + token, "Content-Type": "application/json"}
    });
    const data = await response.json();
    if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Check the supplied values.");
    return data as T;
  }

  async function run(work: () => Promise<void>) {
    setError("");
    setBusy(true);
    try { await work(); }
    catch (failure) { setError(failure instanceof Error ? failure.message : "Request failed"); }
    finally { setBusy(false); }
  }

  function login(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    void run(async () => {
      const bytes = new TextEncoder().encode(data.get("username") + ":" + data.get("password"));
      const token = btoa(String.fromCharCode(...bytes));
      const session = await api<{role: string}>("/session", {}, token);
      const items = await api<Case[]>("/cases", {}, token);
      setAuth(token);
      setRole(session.role);
      setCases(items);
      setSelected(items[0]);
    });
  }

  useEffect(() => {
    if (!selected || !auth) return;
    const controller = new AbortController();
    const caseId = selected.id;
    api<Review[]>("/cases/" + caseId + "/reviews", {signal: controller.signal})
      .then(setReviews)
      .catch((failure: Error) => {
        if (!controller.signal.aborted) setError(failure.message);
      });
    return () => controller.abort();
  }, [selected, auth]);

  function submitReview(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected) return;
    const form = event.currentTarget;
    const payload = Object.fromEntries(new FormData(form));
    const path = "/cases/" + selected.id + "/reviews";
    void run(async () => {
      await api(path, {method: "POST", body: JSON.stringify(payload)});
      setReviews(await api<Review[]>(path));
      form.reset();
    });
  }

  function logout() {
    setAuth("");
    setSelected(undefined);
    setAnalysis(undefined);
    setReviews([]);
    setPolicies(undefined);
    setSearchOpen(false);
    setError("");
  }

  return <>
    <header><div className="brand"><span aria-hidden="true">CT</span> ClaimTrace</div>
      {auth && <div className="header-actions"><span>{role}</span><button disabled={busy} onClick={logout}>Sign out</button></div>}
    </header>
    {!auth ? <main className="signin"><div className="intro"><p className="eyebrow">Revenue cycle operations</p>
      <h1>Trace each denial to the policy.</h1><p>Find payer-specific evidence and document the human review in one workspace.</p>
      {demo && <div className="demo"><strong>Synthetic demo accounts</strong><br />analyst / analyst-demo<br />reviewer / reviewer-demo</div>}
    </div><form className="panel" onSubmit={login}><h2>Sign in</h2>
      <label>Username<input name="username" autoComplete="username" required /></label>
      <label>Password<input name="password" type="password" autoComplete="current-password" required /></label>
      <button className="primary" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
      {error && <p role="alert">{error}</p>}
    </form></main> : <main className="workspace">
      <div className="heading"><div><p className="eyebrow">Revenue cycle operations</p><h1>Denial workbench</h1></div>
        <button disabled={busy} onClick={() => setSearchOpen(!searchOpen)}>{searchOpen ? "Close policy search" : "Search policies"}</button></div>
      {error && <p className="error" role="alert">{error}</p>}
      {searchOpen && <section className="panel">
        <h2>Policy search</h2>
        <form className="search" onSubmit={event => {
          event.preventDefault();
          const data = new FormData(event.currentTarget);
          const params = new URLSearchParams({payer: String(data.get("payer")), query: String(data.get("query"))});
          void run(async () => setPolicies(await api<Policy[]>("/search?" + params)));
        }}>
          <label>Payer<select name="payer"><option>Northstar</option><option>Harbor</option></select></label>
          <label>Policy terms<input name="query" maxLength={200} required /></label>
          <button className="primary" disabled={busy}>Search</button>
        </form>
        {policies && (policies.length ? policies.map(policy => <PolicyCard key={policy.id} policy={policy} />) : <p>No policies matched.</p>)}
      </section>}
      <div className="layout"><aside className="panel queue"><h2>Case queue <small>{cases.length}</small></h2>
        {cases.map(item => <button key={item.id} aria-pressed={selected?.id === item.id} disabled={busy} onClick={() => {
          if (item.id === selected?.id) return;
          setSelected(item); setAnalysis(undefined); setReviews([]); setError("");
        }}><span>{item.id} · {item.payer}</span><strong>{item.reason}</strong></button>)}
        {cases.length === 0 && <p>No cases in the queue.</p>}
      </aside>
      {selected && <section className="panel detail"><p className="eyebrow">{selected.id} · {selected.payer}</p>
        <h2>{selected.reason}</h2><p>{selected.description}</p>
        <button className="primary" disabled={busy} onClick={() => void run(async () => {
          setAnalysis(await api<Analysis>("/cases/" + selected.id + "/analysis", {method: "POST"}));
        })}>{busy ? "Working…" : "Find evidence"}</button>
        {analysis && <section aria-live="polite"><h3>Policy evidence</h3>
          {analysis.evidence.length ? analysis.evidence.map(policy => <PolicyCard key={policy.id} policy={policy} />)
            : <p>No matching policy in the corpus. Escalate for manual verification.</p>}
        </section>}
        <section><h3>Review history</h3>
          {reviews.length ? reviews.map(review => <article className="policy" key={review.id}>
            <strong>{review.disposition}</strong><p>{review.note}</p><small>{review.reviewer} · {review.created_at} UTC</small>
          </article>) : <p>No reviews recorded.</p>}
          {role === "reviewer" && analysis && <form className="review" onSubmit={submitReview}>
            <label>Disposition<select name="disposition">{analysis.evidence.length > 0 && <option value="accepted">Accept evidence</option>}<option value="escalated">Escalate case</option></select></label>
            <label>Review note<textarea name="note" required maxLength={500} /></label>
            <button disabled={busy}>Save review</button>
          </form>}
        </section>
      </section>}</div>
      <footer>Synthetic claims and policy data</footer>
    </main>}
  </>;
}

function PolicyCard({policy}: {policy: Policy}) {
  return <article className="policy"><small>{policy.id}</small><h4>{policy.title}</h4><blockquote>{policy.text}</blockquote></article>;
}

createRoot(document.getElementById("root")!).render(<App />);
