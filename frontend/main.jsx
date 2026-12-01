import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { ReviewDesk } from "./review-desk.jsx";
import { Queue, Quality, VendorPage, UploadForm } from "./screens.jsx";
import "./style.css";

const initialScenario = "shared";
const blankForm = { legal_name: "", gstin: "", account_number: "", ifsc: "" };
const newId = () => crypto.randomUUID();

export const icons = {
  desk: "M4 4h16v16H4zM4 9h16M12 9v11", queue: "M4 5h16M4 12h16M4 19h16M8 3v4M16 10v4M8 17v4",
  quality: "M4 19V5m0 14h16M8 15l4-5 4 2 4-6", file: "M14 2H6v20h12V6l-4-4zM14 2v5h4M8 12h8m-8 4h6",
  arrow: "M4 12h16m-6-6 6 6-6 6", check: "m5 12 4 4 10-10", alert: "M12 7v6m0 3v1M12 3l10 17H2L12 3z",
  play: "m8 5 12 7-12 7V5z", up: "M12 16V4m-5 5 5-5 5 5M4 16v4h16v-4",
  close: "m6 6 12 12M18 6 6 18", link: "M10 14l4-4M8 16l-2 2a3 3 0 0 1-4-4l5-5a3 3 0 0 1 4 0m5-1 2-2a3 3 0 0 1 4 4l-5 5a3 3 0 0 1-4 0",
  logo: "M5 3h10l4 4v14H5zM14 3v5h5M8 14l2 2 5-5",
  clock: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20zm0-15v5l3 2",
};

export function Icon({ name, size = 17 }) {
  return <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round"><path d={icons[name]} /></svg>;
}

export async function api(path, options = {}) {
  const response = await fetch("/api" + path, { cache: "no-store", ...options });
  const body = await response.json();
  if (!response.ok) throw new Error(typeof body.detail === "string" ? body.detail : "Check the form and try again.");
  return body;
}

export function Status({ state, status, owner }) {
  const text = state === "failed" ? "Run failed" : state === "running" ? "Running"
    : status === "pending" ? (owner === "vendor" ? "Vendor correction" : "Procurement review")
    : status === "approved" ? "Approved" : status === "rejected" ? "Rejected" : "Ready to review";
  return <span className={`status ${status || state || "ready"}`}><i />{text}</span>;
}

function App() {
  const [config, setConfig] = useState(null);
  const [tab, setTab] = useState("desk");
  const [scenario, setScenario] = useState(initialScenario);
  const [record, setRecord] = useState(null);
  const [version, setVersion] = useState(null);
  const [upload, setUpload] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [predicted, setPredicted] = useState(null);
  const confirmKey = React.useRef(null);
  const uploadKey = React.useRef(null);
  const fragment = new URLSearchParams(location.hash.slice(1));
  const vendorId = fragment.get("vendor");
  const vendorToken = fragment.get("token");

  useEffect(() => {
    if (vendorId) return;
    async function initialize() {
      const configuration = await api("/session");
      setConfig(configuration);
      const caseId = sessionStorage.getItem("open-review");
      if (caseId) {
        try { setRecord(await api(`/cases/${caseId}`)); }
        catch { sessionStorage.removeItem("open-review"); }
      }
    }
    initialize().catch(err => setError(err.message));
  }, [vendorId]);

  const latest = record?.runs.at(-1);
  const run = record?.runs.find(item => item.version === version) || latest;
  useEffect(() => {
    if (latest?.state !== "running") return;
    let active = true;
    let timer;
    const stream = new EventSource(`/api/cases/${record.id}/events`);
    function receive(next) {
      if (!active) return;
      if (next.runs.at(-1).state !== "running") stream.close();
      setRecord(next);
    }
    async function refresh() {
      try {
        const next = await api(`/cases/${record.id}`);
        if (!active) return;
        receive(next);
        if (next.runs.at(-1).state !== "running") return;
        timer = setTimeout(refresh, 650);
      } catch (err) {
        if (active) {
          setError(err.message);
          timer = setTimeout(refresh, 2000);
        }
      }
    }
    stream.onmessage = event => receive(JSON.parse(event.data));
    stream.onerror = () => { stream.close(); if (active) refresh(); };
    return () => { active = false; clearTimeout(timer); stream.close(); };
  }, [record?.id, latest?.id, latest?.state]);

  useEffect(() => {
    if (!record || latest?.state === "running") return;
    const id = record.id;
    async function onFocus() {
      try {
        const next = await api(`/cases/${id}`);
        setRecord(current => current?.id === id ? next : current);
      } catch { /* The existing case can still be read if connectivity drops. */ }
    }
    window.addEventListener("focus", onFocus);
    return () => window.removeEventListener("focus", onFocus);
  }, [record?.id, latest?.state]);

  async function action(task) {
    setError("");
    setBusy(true);
    try { await task(); }
    catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  function show(next) {
    setRecord(next);
    sessionStorage.setItem("open-review", next.id);
    setVersion(null);
    setTab("desk");
  }

  async function startSample() {
    if (!config) return;
    confirmKey.current ||= newId();
    await action(async () => {
      show(await api(`/samples/${scenario}/${confirmKey.current}`, { method: "POST" }));
      confirmKey.current = null;
    });
  }

  function changeScenario(next) {
    confirmKey.current = null;
    setScenario(next);
    sessionStorage.removeItem("open-review");
    setRecord(null);
    setVersion(null);
    setPredicted(null);
    setError("");
  }

  if (vendorId) return <VendorPage id={vendorId} token={vendorToken} />;

  return <div className="app">
    <aside className="sidebar">
      <a className="brand" href="/" aria-label="Vendor Desk home">
        <span className="brand-mark"><Icon name="logo" size={23} /></span>
        <span>Vendor Desk<small>Procurement operations</small></span>
      </a>
      <div className="side-label">Workspace</div>
      <nav aria-label="Workspace">
        {[["desk", "Review desk"], ["queue", "Case history"], ["quality", "Quality checks"]].map(([key, text]) =>
          <button className={tab === key ? "nav-link active" : "nav-link"} key={key} onClick={() => setTab(key)} aria-current={tab === key ? "page" : undefined}><Icon name={key} />{text}</button>
        )}
      </nav>
      <div className="side-foot">
        <span className="side-light" /><span>Demo workspace</span>
        <small>Synthetic vendor registry</small>
      </div>
    </aside>
    <main className="main">
      <header className="topbar">
        <span>Procurement <span className="crumb">/</span> <strong>{{ desk: "Review desk", queue: "Case history", quality: "Quality checks" }[tab]}</strong></span>
        <button className="button secondary compact" onClick={() => { setError(""); setUpload(true); }}><Icon name="up" /> New submission</button>
      </header>
      {error && <div role="alert" className="notice error"><span>{error}</span><button onClick={() => setError("")} aria-label="Dismiss error"><Icon name="close" /></button></div>}
      {tab === "desk" && <ReviewDesk
        key={record?.id || scenario} scenario={scenario} scenarios={config?.scenarios}
        record={record} run={run} latest={latest} mode={config?.mode}
        busy={busy || !config} changeScenario={changeScenario} startSample={startSample}
        setVersion={setVersion} predicted={predicted} setPredicted={setPredicted}
        refresh={() => action(async () => show(await api(`/cases/${record.id}`)))}
        retry={() => action(async () => show(await api(`/cases/${record.id}/retry/${newId()}`, { method: "POST" })))}
        vary={(choice) => action(async () => show(await api(`/cases/${record.id}/variations/${choice}/${newId()}`, { method: "POST" })))}
      />}
      {tab === "queue" && <Queue onOpen={id => action(async () => { setPredicted(null); show(await api(`/cases/${id}`)); })} onBack={() => setTab("desk")} />}
      {tab === "quality" && <Quality />}
    </main>
    {upload && <UploadForm initial={blankForm} busy={busy} error={error} close={() => {
      uploadKey.current = null;
      setError("");
      setUpload(false);
    }} submit={async data => {
      uploadKey.current ||= newId();
      for (const key of ["tax", "bank"]) if (!data.get(key)?.size) data.delete(key);
      await action(async () => {
        show(await api(`/cases/${uploadKey.current}/submit`, { method: "POST", body: data }));
        uploadKey.current = null;
        setUpload(false);
      });
    }} />}
  </div>;
}

createRoot(document.getElementById("root")).render(<App />);
