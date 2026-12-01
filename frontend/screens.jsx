import React, { useEffect, useRef, useState } from "react";
import { api, Icon, Status } from "./main.jsx";

// The table container and slot pattern are adapted from satnaing/shadcn-admin.
// See THIRD_PARTY_NOTICES.md for the MIT license.
function Table(props) {
  return <div data-slot="table-container" className="table-scroll">
    <table data-slot="table" {...props} />
  </div>;
}

const titleCase = value => value ? value[0].toUpperCase() + value.slice(1) : "—";

export function Queue({ onOpen, onBack }) {
  const [rows, setRows] = useState(null);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("");
  const [descending, setDescending] = useState(true);
  useEffect(() => {
    api("/cases").then(setRows).catch(err => setError(err.message));
  }, []);
  const filtered = (rows || []).filter(row => (!filter || row.status === filter)
    && row.vendor.toLowerCase().includes(search.trim().toLowerCase()));
  if (!descending) filtered.reverse();
  return <div className="workspace">
    <div className="page-intro"><div><h1>Case history</h1><p>Find submissions, their decisions, and who needs to act.</p></div></div>
    <div className="queue-stats">
      {[["Approved", "approved", null], ["Waiting on vendor", "pending", "vendor"], ["Waiting on procurement", "pending", "procurement"]].map(([label, status, owner]) => <div key={label}>
        <strong>{rows ? rows.filter(row => row.status === status && row.next_owner === owner).length : "—"}</strong><span>{label}</span>
      </div>)}
    </div>
    <section className="surface">
      <div className="table-tools"><input aria-label="Search vendor" placeholder="Search vendor…" value={search} onChange={event => setSearch(event.target.value)} />
        <select aria-label="Filter by status" value={filter} onChange={event => setFilter(event.target.value)}>
          <option value="">All statuses</option><option value="approved">Approved</option><option value="pending">Pending</option><option value="rejected">Rejected</option>
        </select></div>
      {error ? <p role="alert" className="empty">{error}</p> : !rows ? <p className="empty">Loading case history…</p> : !filtered.length
        ? <div className="empty"><Icon name="queue" size={24} /><p>{rows.length ? "No cases match these filters." : "Run a review to see it here."}</p>{!rows.length && <button className="button secondary" onClick={onBack}>Open review desk</button>}</div>
        : <Table><thead><tr><th scope="col">Vendor</th><th scope="col">Status</th><th scope="col">Next owner</th><th scope="col" aria-sort={descending ? "descending" : "ascending"}><button className="text-button" onClick={() => setDescending(!descending)}>Last checked {descending ? "↓" : "↑"}</button></th></tr></thead>
          <tbody>{filtered.map(row => <tr key={row.id}>
            <td><button className="table-link" onClick={() => onOpen(row.id)}>{row.vendor} <Icon name="arrow" size={14} /></button></td>
            <td><Status state={row.state} status={row.status} owner={row.next_owner} /></td><td>{titleCase(row.next_owner)}</td>
            <td>{new Date(row.updated).toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" })}</td>
          </tr>)}</tbody></Table>}
      </section>
  </div>;
}

export function Quality() {
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function run() {
    setBusy(true);
    setError("");
    try { setResult(await api("/evaluation")); }
    catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }
  const fields = result?.rows.flatMap(row => row.fields) || [];
  const decisionPassed = row => row.expected.every((value, i) => value === row.observed[i]);
  return <div className="workspace">
    <div className="page-intro"><div><h1>Quality checks</h1><p>Compare the expected and observed results on five labeled, synthetic submissions.</p></div>
      <button className="button primary" onClick={run} disabled={busy}><Icon name="play" /> {busy ? "Evaluating…" : "Run evaluation"}</button></div>
    {error && <p role="alert" className="notice error">{error}</p>}
    {result ? <>
      <p className="test-mode">Evaluation uses local PDF text extraction and the live policy engine.</p>
      <div className="queue-stats">
        <div><strong>{fields.filter(field => field.expected === field.observed).length}/{fields.length}</strong><span>Correct extracted fields</span></div>
        <div><strong>{fields.filter(field => field.evidence).length}/{fields.length}</strong><span>Located source passages</span></div>
        <div><strong>{result.rows.filter(decisionPassed).length}/{result.rows.length}</strong><span>Correct decisions and owners</span></div>
      </div>
      <div className="surface evaluation-results">{result.rows.map(row => <details key={row.label}>
        <summary><span>{row.label}</span><span className={decisionPassed(row) ? "muted-green" : "muted-amber"}>{decisionPassed(row) ? "Passed" : "Inspect result"}</span></summary>
        <p>Expected {row.expected.filter(Boolean).join(" / ")} · Observed {row.observed.filter(Boolean).join(" / ")}</p>
        <Table><thead><tr><th scope="col">Field</th><th scope="col">Expected</th><th scope="col">Observed</th><th scope="col">Evidence</th></tr></thead>
          <tbody>{row.fields.map(field => <tr key={field.field}><td>{field.field.replaceAll("_", " ")}</td><td>{field.expected}</td><td>{field.observed || "Unresolved"}</td><td>{field.evidence ? "Located" : "Unlocated"}</td></tr>)}</tbody>
        </Table>
      </details>)}</div>
    </> : <section className="surface empty"><Icon name="quality" size={26} /><p>Run the labeled sample suite to see extraction, evidence, and decision results.</p></section>}
  </div>;
}

export function UploadForm({ close, initial, submit, busy, error }) {
  const dialog = useRef();
  useEffect(() => { dialog.current.showModal(); }, []);
  return <dialog ref={dialog} className="upload-dialog" onCancel={event => { event.preventDefault(); if (!busy) close(); }}>
    <div className="dialog-header"><div><h2>New vendor submission</h2><p>Use fictional vendor details and supporting PDFs.</p></div>
      <button className="icon-button" aria-label="Close" onClick={close} disabled={busy}><Icon name="close" /></button></div>
    {error && <p role="alert" className="notice error">{error}</p>}
    <form onSubmit={event => { event.preventDefault(); submit(new FormData(event.target)); }}>
      <label>Registered legal name<input name="legal_name" defaultValue={initial.legal_name} required maxLength="200" /></label>
      <div className="form-row"><label>GSTIN<input name="gstin" defaultValue={initial.gstin} maxLength="40" /></label>
        <label>IFSC<input name="ifsc" defaultValue={initial.ifsc} maxLength="40" /></label></div>
      <label>Bank account number<input name="account_number" defaultValue={initial.account_number} inputMode="numeric" maxLength="40" /></label>
      <div className="form-row"><label>GST registration<input type="file" name="tax" accept="application/pdf,.pdf" /></label>
        <label>Bank letter<input type="file" name="bank" accept="application/pdf,.pdf" /></label></div>
      <p className="form-help">Each file can be up to 2 MB and 10 pages.</p>
      <button type="submit" className="button primary" disabled={busy}><Icon name="play" /> {busy ? "Starting…" : "Run review"}</button>
    </form>
  </dialog>;
}

export function VendorPage({ id, token }) {
  const [record, setRecord] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const requestKey = useRef(null);
  const headers = { "X-Vendor-Token": token || "" };
  useEffect(() => {
    let active = true;
    let timeout;
    async function refresh() {
      try {
        const next = await api(`/vendor/${id}`, { headers: { "X-Vendor-Token": token || "" } });
        if (!active) return;
        setRecord(next);
        if (next.state === "running") timeout = setTimeout(refresh, 650);
      } catch (err) { if (active) setError(err.message); }
    }
    refresh();
    return () => { active = false; clearTimeout(timeout); };
  }, [id, token, record?.state]);
  async function correct(event) {
    event.preventDefault();
    setError("");
    setBusy(true);
    requestKey.current ||= crypto.randomUUID();
    const data = new FormData(event.target);
    for (const key of ["tax", "bank"]) if (!data.get(key)?.size) data.delete(key);
    try {
      setRecord(await api(`/vendor/${id}/corrections/${requestKey.current}`, { method: "POST", headers, body: data }));
      requestKey.current = null;
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }
  return <main className="vendor-page">
    <a className="brand" href="/"><span className="brand-mark"><Icon name="logo" size={23} /></span><span>Vendor Desk<small>Vendor submission</small></span></a>
    <section className="surface vendor-card">
      <h1>{record?.vendor || "Vendor submission"}</h1>
      {error && <p role="alert" className="notice error">{error}</p>}
      {record && <>
        <Status state={record.state} status={record.decision?.status} owner={record.decision?.next_owner} />
        <p className="form-help">Submission version {record.version}</p>
        {record.decision?.messages.map(message => <p key={message}>{message}</p>)}
        {record.state === "running" && <p>Your replacement documents are being checked.</p>}
        {record.state === "failed" && <p>The review could not finish. Contact your procurement reviewer to retry it.</p>}
        {record.can_correct && <form className="correction-form" onSubmit={correct}>
          <h2>Replace a document</h2>
          <label>GST registration<input type="file" name="tax" accept="application/pdf,.pdf" /></label>
          <label>Bank letter<input type="file" name="bank" accept="application/pdf,.pdf" /></label>
          <button className="button primary" disabled={busy}>{busy ? "Submitting…" : "Submit correction"} <Icon name="arrow" /></button>
          {record.vendor === "Northstar Packaging Private Limited" && <a className="text-button" href="/api/samples/correction.pdf" download>Download the sample replacement letter</a>}
        </form>}
      </>}
      {!record && !error && <p>Loading submission…</p>}
    </section>
  </main>;
}
