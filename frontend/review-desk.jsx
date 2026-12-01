import React, { useEffect, useState } from "react";
import { Icon, Status } from "./main.jsx";

const stages = {
  intake: "Receive files", extract: "Extract fields", verify: "Check evidence",
  policy: "Apply policy", save: "Save decision",
};
const names = { bank: "Bank letter", tax: "GST registration" };
const rules = {
  "tax.legal_name": "Registered legal name", "tax.gstin": "GST identification",
  "bank.account_holder": "Account holder", "bank.account_number": "Account number",
  "bank.ifsc": "Bank routing code", "registry.duplicate": "Existing vendor",
  "registry.identity_conflict": "Registry identity conflict", "registry.shared_account": "Shared bank account",
};
const outcomes = { approved: "Approved", pending: "Pending", rejected: "Rejected" };
const scenarioNames = { shared: "Shared bank account", clean: "Clean submission", mismatch: "Different account holder", duplicate: "Already active vendor", missing: "Missing bank letter" };

function DocPreview({ scenario, record, run, selected, setSelected }) {
  const [kind, setKind] = useState(scenario === "missing" ? "tax" : "bank");
  const [page, setPage] = useState(1);
  const files = run?.documents || {};
  const evidence = selected?.evidence?.[0];
  useEffect(() => {
    if (!evidence) return;
    const found = Object.keys(files).find(key => files[key] === evidence.document_id);
    if (found) {
      setKind(found);
      setPage(evidence.page);
    }
  }, [evidence, run?.id]);
  const activeKind = record && !files[kind] && Object.keys(files).length ? Object.keys(files)[0] : kind;
  const filename = files[activeKind];
  const boxes = run?.highlights.find(entry => entry.evidence.quote === evidence?.quote
    && entry.evidence.document_id === filename && entry.evidence.page === page)?.boxes || [];
  const image = record ? (filename && `/api/cases/${record.id}/documents/${filename}/${page}.png`)
    : `/api/samples/${scenario}/${activeKind}.png`;

  return <section className="document-panel" aria-label="Document preview">
    <div className="document-toolbar">
      <div className="document-tabs" aria-label="Documents">
        {Object.entries(names).map(([key, label]) =>
          <button className={activeKind === key ? "document-tab selected" : "document-tab"} key={key}
            disabled={record ? !files[key] : scenario === "missing" && key === "bank"}
            onClick={() => { setKind(key); setPage(1); setSelected(null); }}>
            <Icon name="file" size={14} />{label}
          </button>
        )}
      </div>
      <span className="page-number">PAGE {String(page).padStart(2, "0")}</span>
    </div>
    <div className="document-stage">
      {image ? <div className="document-paper">
        <img alt={`${names[activeKind]}, page ${page}`} src={image} />
        {boxes.map(([left, top, width, height], i) =>
          <div className="highlight" key={i} style={{left: `${left * 100}%`, top: `${top * 100}%`, width: `${width * 100}%`, height: `${height * 100}%`}} />
        )}
      </div> : <div className="no-document"><Icon name="file" size={28} /><p>This submission has no documents.</p></div>}
    </div>
    <div className="document-footer"><span><Icon name="file" size={13} /> {names[activeKind]}</span><span>{record?.scenario === "upload" ? "Uploaded document" : "Synthetic document"}</span></div>
  </section>;
}

function StageList({ run }) {
  return <ol className="stages" aria-label="Review progress">
    {Object.entries(stages).map(([key, label]) => {
      const last = run?.events.findLast(event => event.stage === key);
      return <li key={key} className={last?.state || ""}>
        <span className="stage-icon">{last?.state === "done" ? <Icon name="check" size={13} />
          : last?.state === "failed" ? <Icon name="close" size={13} />
          : last?.state === "running" ? <i className="spinner" /> : <i className="stage-dot" />}</span>
        <span>{label}</span>
        <small>{last?.state === "done" ? "Complete" : last?.state === "failed" ? "Failed" : last?.state === "running" ? "In progress" : "Waiting"}</small>
      </li>;
    })}
  </ol>;
}

function FindingList({ findings, selected, select }) {
  const [showPassed, setShowPassed] = useState(false);
  const failed = findings.filter(item => item.outcome !== "passed");
  const passed = findings.filter(item => item.outcome === "passed");
  const shown = showPassed || !failed.length ? [...failed, ...passed] : failed;
  return <>
    <div className="section-line"><h3>Findings</h3><span>{passed.length} passed · {failed.length} flagged</span></div>
    <ul className="finding-list">
      {shown.map(finding => <li key={finding.rule_id}>
        <button className={selected?.rule_id === finding.rule_id ? "finding active" : "finding"}
          aria-expanded={selected?.rule_id === finding.rule_id} onClick={() => select(selected?.rule_id === finding.rule_id ? null : finding)}>
          <span className={finding.outcome === "passed" ? "result-icon okay" : "result-icon flag"}><Icon name={finding.outcome === "passed" ? "check" : "alert"} size={15} /></span>
          <span><strong>{rules[finding.rule_id]}</strong><small>{finding.reason}</small></span>
          <Icon name="arrow" size={14} />
        </button>
        {selected?.rule_id === finding.rule_id && <div className="finding-details">
          {Object.entries(finding.compared_values).map(([key, value]) =>
            <div key={key}><span>{({form: "Submitted", document: "Document", account_ending: "Account ending"})[key] || key}</span><b>{value || "—"}</b></div>
          )}
          {!!finding.registry_vendor_ids.length && <div><span>Registry record</span><b>{finding.registry_vendor_ids.join(", ")}</b></div>}
          {finding.evidence.map((evidence, index) => <blockquote key={index}>{evidence.quote}<small>Page {evidence.page}</small></blockquote>)}
        </div>}
      </li>)}
    </ul>
    {!!failed.length && !!passed.length && <button className="text-button" onClick={() => setShowPassed(!showPassed)}>
      {showPassed ? "Hide passed checks" : `Show ${passed.length} passed checks`}
    </button>}
  </>;
}

function Changes({ record, run }) {
  const prior = record.runs.slice(0, run.version - 1).reverse().find(item => item.decision);
  if (!prior || !run.decision) return null;
  const before = new Map(prior.decision.findings.map(item => [item.rule_id, item]));
  const changes = run.decision.findings.filter(item => {
    const previous = before.get(item.rule_id);
    return !previous || previous.outcome !== item.outcome ||
      previous.compared_values.document !== item.compared_values.document;
  });
  return <div className="change-note">
    <strong>Version {prior.version} → {run.version}</strong>
    <span>{outcomes[prior.decision.status]} → {outcomes[run.decision.status]}</span>
    {changes.length
      ? changes.map(item => <small key={item.rule_id}>{rules[item.rule_id]}{item.compared_values.document
        ? ` · ${before.get(item.rule_id)?.compared_values.document || "Unverified"} → ${item.compared_values.document}`
        : ` · ${item.reason}`}</small>)
      : <small>Verified fields and decision stayed the same.</small>}
  </div>;
}

export function ReviewDesk({
  scenario, scenarios, record, run, latest, mode, busy, changeScenario, startSample,
  setVersion, predicted, setPredicted, refresh, vary, retry,
}) {
  const [selected, setSelected] = useState(null);
  const [choice, setChoice] = useState("");
  const [prediction, setPrediction] = useState("");
  const [copied, setCopied] = useState(false);
  const decision = run?.decision;
  const currentScenario = record?.scenario || scenario;
  const vendorName = record?.form.legal_name || "Northstar Packaging Private Limited";
  const label = currentScenario === "upload" ? "Vendor submission" : scenarioNames[currentScenario];
  const vendorUrl = record && `${location.origin}/#vendor=${record.id}&token=${record.vendor_token}`;
  const actionRequired = decision?.findings.some(finding => finding.owner === "vendor");
  useEffect(() => { setSelected(null); setCopied(false); }, [run?.id]);

  return <div className="workspace">
    <div className="page-intro">
      <div><h1>Vendor review desk</h1><p>Review a submission and trace each decision to its source.</p></div>
      <label className="sample-select">Sample case
        <select value={currentScenario} onChange={event => changeScenario(event.target.value)} disabled={busy && !!scenarios}>
          {currentScenario === "upload" && <option value="upload" disabled>Vendor submission</option>}
          {Object.entries(scenarios || scenarioNames).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
        </select>
      </label>
    </div>
    <div className="case-bar">
      <div className="case-identity"><div className="case-icon"><Icon name="file" size={23} /></div>
        <div><h2>{vendorName}</h2><p>{label}<span>·</span>{(record?.form.gstin || "06ZZZZZ0000Z1Z0")}, India</p></div>
      </div>
      <div className="case-controls">
        <Status state={run?.state} status={decision?.status} owner={decision?.next_owner} />
        {!record ? <button className="button primary" disabled={busy} onClick={startSample}><Icon name="play" size={16} /> Run review</button>
          : run.state === "running" ? <button className="button secondary" onClick={refresh} disabled={busy}>Refresh</button>
          : run.state === "failed" ? <button className="button primary" onClick={retry} disabled={busy}>Retry review</button>
          : <button className="button secondary" disabled={latest?.state === "running"} onClick={() => changeScenario(currentScenario === "upload" ? "shared" : currentScenario)}>New sample run</button>}
      </div>
    </div>
    {!!record && record.runs.length > 1 && <div className="version-bar" aria-label="Run history">
      <span>Versions</span>{record.runs.map(item =>
        <button key={item.id} aria-pressed={run.id === item.id} onClick={() => setVersion(item.version)}>
          v{item.version} · {item.label}
        </button>)}
    </div>}
    <div className="review-grid">
      <DocPreview key={run?.id || currentScenario} scenario={currentScenario} record={record} run={run} selected={selected} setSelected={setSelected} />
      <section className="review-panel" aria-label="Review results">
        <div className="panel-inner" aria-live="polite">
          {!decision && <div className="panel-intro">
            <h2>{run?.state === "failed" ? "The review stopped" : "Review progress"}</h2>
            <p>{run?.state === "failed" ? "Retry to resume the review. The uploaded documents are saved."
              : record ? "Checks update as each stage completes." : "Start the review to see how the submission is checked."}</p>
          </div>}
          {decision && <div className={`decision-summary ${decision.status}`}>
            <Icon name={decision.status === "approved" ? "check" : "alert"} size={20} />
            <div><h2>{decision.status === "approved" ? "Ready to onboard" : decision.status === "rejected" ? "Existing vendor found"
              : decision.next_owner === "procurement" ? "Procurement needs to review" : "Vendor action needed"}</h2>
              <p>{decision.findings.find(finding => decision.status === "rejected"
                ? finding.outcome === "duplicate" : finding.owner && finding.owner === decision.next_owner)?.reason
                || "All required document checks passed."}</p>
            </div>
          </div>}
          {decision && actionRequired && <div className="correction-links">
            <a className="button secondary compact" href={vendorUrl} target="_blank" rel="noreferrer"><Icon name="link" size={15} /> Open vendor view</a>
            <button className="text-button" onClick={async () => {
              try { await navigator.clipboard.writeText(vendorUrl); setCopied(true); } catch { setCopied(false); }
            }}>{copied ? "Copied" : "Copy link"}</button>
          </div>}
          {record && <Changes record={record} run={run} />}
          {decision ? <FindingList key={run.id} findings={decision.findings} selected={selected} select={setSelected} />
            : <StageList run={run} />}
          {decision && <details className="timeline"><summary>Run timeline</summary><StageList run={run} /></details>}
          {predicted && run?.version === predicted.version && decision && <div className="prediction">
            Expected {outcomes[predicted.status]} · Observed {outcomes[decision.status]}
          </div>}
          {record?.scenario === "clean" && decision && <details className="variation">
            <summary>Try a document variation</summary>
            <label>Replacement bank letter<select value={choice} onChange={event => setChoice(event.target.value)}>
              <option value="">Choose a variation</option><option value="layout">Same facts, different layout</option><option value="shared">Account shared with another vendor</option>
            </select></label>
            <label>Predict the outcome<select value={prediction} onChange={event => setPrediction(event.target.value)}>
              <option value="">Choose a status</option>{Object.entries(outcomes).map(([key, value]) => <option key={key} value={key}>{value}</option>)}
            </select></label>
            <button className="button primary" disabled={!choice || !prediction || busy || latest.state === "running"} onClick={() => {
              setPredicted({status: prediction, version: latest.version + 1}); vary(choice);
            }}>Run variation <Icon name="arrow" size={15} /></button>
          </details>}
        </div>
        <div className="review-footer"><span className="side-light" />{run ? (run.extraction_version.endsWith(":local") ? "Local PDF text extraction" : "Gemini extraction") : mode === "gemini" ? "Gemini extraction" : "Local PDF text extraction"}<span>·</span>Versioned policy</div>
      </section>
    </div>
  </div>;
}
