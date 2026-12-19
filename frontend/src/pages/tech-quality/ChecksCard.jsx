import { useEffect, useState } from "react";
import { apiJson } from "../../utils/api";
export default function ChecksCard({ companyName }) {
 const [data,setData]=useState(null);
 useEffect(()=>{ if(companyName) apiJson(`/github/checks/${encodeURIComponent(companyName)}`).then(setData).catch(()=>setData({available:false,reason:"not available with current token"})); },[companyName]);
 if(!data) return null;
 return <section className="q-metric-panel"><h2>GitHub Actions and Dependabot</h2>{data.available ? <p>Actions: {data.actions?`${data.actions.success}/${data.actions.total} succeeded, ${data.actions.failure} failed`:"not available"}. Dependabot open alerts: {data.dependabot?data.dependabot.open:"not available"}.</p> : <p>Not available with current token. Grant Actions read and Dependabot alerts read, then re-sync GitHub.</p>}</section>;
}
