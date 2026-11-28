import React,{useState} from 'react';
import {api} from './api.js';
const BASE=(import.meta.env.VITE_API_URL||'http://127.0.0.1:5000/api').replace(/\/$/,'');
function uploadFile(token,kind,file,onProgress){
 return new Promise((resolve,reject)=>{
  const xhr=new XMLHttpRequest();xhr.open('PUT',`${BASE}/readings/large/${token}/${kind}`);
  xhr.setRequestHeader('Content-Type','application/octet-stream');xhr.timeout=900000;
  xhr.upload.onprogress=e=>{if(e.lengthComputable)onProgress(Math.round(e.loaded/e.total*100))};
  xhr.onload=()=>{let data;try{data=JSON.parse(xhr.responseText)}catch{};if(xhr.status>=200&&xhr.status<300)resolve(data);else reject(Error(data?.error||data?.detail||`HTTP ${xhr.status}`))};
  xhr.onerror=()=>reject(Error('Upload connection failed'));xhr.ontimeout=()=>reject(Error('Upload timed out'));xhr.onabort=()=>reject(Error('Upload cancelled'));xhr.send(file);
 });
}
export default function RawUploadPanel({busy,run,onAdded}){
 const [electricity,setElectricity]=useState(null),[weather,setWeather]=useState(null),[report,setReport]=useState(null),[token,setToken]=useState(null),[status,setStatus]=useState('');
 function select(setter,e){setter(e.target.files[0]||null);setReport(null);setToken(null);setStatus('')}
 async function preview(){
  setReport(null);setToken(null);
  if([electricity,weather].some(f=>f.size>1024**3))throw Error('Each CSV must be at most 1 GiB');
  try{
   const s=await api('/readings/large/session',{});
   setStatus('Uploading electricity…');await uploadFile(s.token,'electricity',electricity,p=>setStatus(`Uploading electricity: ${p}%`));
   setStatus('Uploading weather…');await uploadFile(s.token,'weather',weather,p=>setStatus(`Uploading weather: ${p}%`));
   setStatus('Running ETL…');const r=await api('/readings/large/process',{token:s.token,commit:false});setToken(s.token);setReport(r);setStatus('Preview complete');
  }catch(e){setStatus('Preview failed');throw e}
 }
 async function commit(){try{setStatus('Saving processed readings…');const r=await api('/readings/large/process',{token,commit:true});setReport(r);setToken(null);setStatus('Saved');await onAdded()}catch(e){setStatus('Save failed');throw e}}
 const cols=['timestamp','consumption_kwh','temperature','humidity','radiation','cloud'];
 return <section className="panel"><h2>Upload raw electricity and weather CSVs</h2><p>Large files supported (up to 1 GiB each). ETL filters BR02 and M01 at the configured coordinates, aggregates complete hours and skips existing timestamps.</p><div className="formgrid"><label>Electricity CSV<input type="file" accept=".csv,text/csv" disabled={busy} onChange={e=>select(setElectricity,e)}/></label><label>Weather CSV<input type="file" accept=".csv,text/csv" disabled={busy} onChange={e=>select(setWeather,e)}/></label></div><div className="inline"><button className="primary" disabled={busy||!electricity||!weather} onClick={()=>run(preview)}>Preview ETL</button><button className="primary" disabled={busy||!token||!report?.ready||!!report?.added} onClick={()=>{if(window.confirm('Append these processed readings to the connected database?'))run(commit)}}>Upload processed readings</button></div><p role="status">{status}</p>{report&&<><p>Database: {report.database_path}</p><p>Electricity selected: {report.electricity_selected} / {report.electricity_rows} · Weather selected: {report.weather_selected} / {report.weather_rows}</p><p>Incomplete hours: {report.incomplete_hours} · Old hours skipped: {report.old_hours_skipped} · Ready: {report.ready} · Added: {report.added}</p><p>Usable new ML feature rows: {report.usable_new_features}</p><p>Latest stored: {report.latest_stored||'None'} · New range: {report.first_new||'None'} — {report.last_new||'None'}</p>{!report.ready&&<p>No complete new hours after the database cutoff.</p>}<div className="tablewrap"><table><thead><tr>{cols.map(k=><th key={k}>{k}</th>)}</tr></thead><tbody>{report.preview.map(r=><tr key={r.timestamp}>{cols.map(k=><td key={k}>{r[k]??'—'}</td>)}</tr>)}</tbody></table></div></>}</section>
}
