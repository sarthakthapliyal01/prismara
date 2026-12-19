import { useEffect, useState } from "react";
import { apiJson, apiPost } from "../../utils/api";
export default function WebhookSettings({ companyName }) {
 const [items,setItems]=useState([]); const [secret,setSecret]=useState("");
 const load=()=>{ if(companyName) apiJson(`/webhooks/settings/${encodeURIComponent(companyName)}`).then(setItems).catch(()=>{}); };
 useEffect(load,[companyName]);
 const regen=async p=>{ const r=await apiPost(`/webhooks/settings/${encodeURIComponent(companyName)}/${p}/regenerate`,{}); setSecret(`${p}: ${r.secret}`); load(); };
 return <section className="q-metric-panel"><h2>Webhooks and auto-sync</h2><p>Payload URL is your backend URL plus the path below. GitHub: content type application/json, secret shown once, events pull_request and push. Jira: append ?token=SECRET to the payload URL or send x-webhook-token header, events issue/sprint updated. Scheduled auto-sync runs per AUTO_SYNC_INTERVAL_HOURS (default 6) unless AUTO_SYNC_ENABLED=false.</p>{items.map(i=><div key={i.provider}><p>{i.provider}: {i.configured?"configured":"not configured"} — {i.payloadPath} — events {i.events.join(", ")}</p><button type="button" onClick={()=>regen(i.provider)}>Generate / regenerate secret</button></div>)}{secret && <p>Copy now (shown once): {secret}</p>}</section>;
}
