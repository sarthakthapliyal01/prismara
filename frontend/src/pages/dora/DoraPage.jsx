import { useEffect, useState } from "react";
import { EmptyState, PageHeader } from "../../components/ui/ProductUI";
import MetricCard from "../../components/ui/MetricCard";
import { apiJson } from "../../utils/api";
export default function DoraPage({ companyName }) {
 const [data,setData]=useState(null); const [error,setError]=useState("");
 useEffect(()=>{ if(!companyName) return; apiJson(`/dora/${encodeURIComponent(companyName)}`).then(setData).catch(e=>setError(e.message||"DORA metrics unavailable")); },[companyName]);
 if(error) return <section className="q-page"><PageHeader eyebrow="Delivery" title="DORA metrics" description="Proxy metrics from synced pull requests and releases." /><EmptyState title="DORA metrics unavailable" description={error} /></section>;
 if(!data) return <section className="q-page"><PageHeader eyebrow="Delivery" title="DORA metrics" description="Proxy metrics from synced pull requests and releases." /><EmptyState loading /></section>;
 return <section className="q-page"><PageHeader eyebrow="Delivery" title="DORA metrics" description={data.proxyNote} />
 {!data.mergedPrs ? <EmptyState title="No synced pull request data" description="Connect GitHub and sync merged pull requests to see DORA proxy metrics." /> : <>
 <div className="q-metric-grid">
 <MetricCard label="Lead time for changes (proxy)" value={data.leadTimeHours==null?"—":`${data.leadTimeHours}h`} description="Median PR created to merged; not deployment lead time" />
 <MetricCard label="Merged PRs" value={data.mergedPrs} description="Deployment-frequency proxy" />
 <MetricCard label="Change failure rate" value={data.changeFailureRate==null?"—":`${data.changeFailureRate}%`} description={data.failureDataAvailable?"Bug/Incident share vs merged PRs":"Insufficient incident data"} />
 <MetricCard label="MTTR" value={data.mttrHours==null?"—":`${data.mttrHours}h`} description={data.failureDataAvailable?"Median Bug/Incident resolution time":"Insufficient incident data"} />
 </div>
 {data.failureNote && <EmptyState title="Change failure rate and MTTR need more data" description={data.failureNote} />}
 <section className="q-metric-panel"><h2>Merged PRs per week (12 weeks)</h2>{data.mergedPerWeek.map(w=><p key={w.weekStart}>{w.weekStart}: {w.mergedPrs} merged{w.leadTimeHours!=null?`, median lead ${w.leadTimeHours}h`:""}</p>)}</section>
 <section className="q-metric-panel"><h2>Releases per month</h2>{data.releasesPerMonth.map(m=><p key={m.month}>{m.month}: {m.releases}</p>)}</section></>}
 </section>;
}
