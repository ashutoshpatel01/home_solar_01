const express = require('express');
const cors = require('cors');
const ml = require('./ml.service');
const read = require('./database');
const app = express();
app.use(cors({origin:process.env.FRONTEND_URL || 'http://localhost:5173'}));
app.use(express.json({limit:'50mb'}));
function bad(message){const e=new Error(message);e.status=400;throw e;}
app.get('/api/health',async(req,res)=>res.json({status:'running',ml:await ml('GET','/health')}));
app.get('/api/households',async(req,res)=>res.json(await read('SELECT * FROM households')));
app.get('/api/households/:id',async(req,res)=>{const rows=await read('SELECT * FROM households WHERE house_id=$1',req.params.id);if(!rows.length)return res.status(404).json({error:'Unknown household'});res.json(rows[0]);});
app.get('/api/readings/:id',async(req,res)=>{
 if(req.params.id!=='BR02')return res.status(404).json({error:'Unknown household'});
 const limit=Number(req.query.limit || 168);if(!Number.isInteger(limit)||limit<1||limit>10000)bad('limit must be 1–10000');
 res.json((await read('SELECT * FROM readings ORDER BY timestamp DESC LIMIT $1',limit)).reverse());
});
app.get('/api/forecast/dates',async(req,res)=>{
 const rows=await read('SELECT timestamp,consumption_kwh,temperature,humidity,radiation FROM readings ORDER BY timestamp');
 const hours=Number(req.query.hours || 24);if(!Number.isInteger(hours)||hours<1||hours>168)bad('hours must be 1–168');
 const dates=[];for(let i=168;i+hours<=rows.length;i++){
 const window=rows.slice(i-168,i+hours);const start=Date.parse(window[0].timestamp);
 if(window.every((r,j)=>Date.parse(r.timestamp)===start+j*3600000) && window.slice(0,168).every(r=>r.consumption_kwh!==null) && window.slice(168).every(r=>r.temperature!==null&&r.humidity!==null&&r.radiation!==null)) dates.push(rows[i].timestamp);
 }res.json({dates});
});
app.get('/api/model/performance',async(req,res)=>res.json(await ml('GET','/model/performance')));
app.get('/api/model/info',async(req,res)=>res.json(await ml('GET','/model/info')));
app.post('/api/predict',async(req,res)=>{
 const {scenario_days,...input}=req.body || {};const days=scenario_days===undefined?30:Number(scenario_days);
 if(!Number.isInteger(days)||days<1||days>31)bad('scenario_days must be 1–31');
 const result=await ml('POST','/predict',input);const t=result.totals;const factor=days*24/result.hourly.length;
 const bill=await ml('POST','/bill',{consumption_kwh:t.consumption_kwh*factor,grid_kwh:t.grid_kwh*factor,export_kwh:t.export_kwh*factor});
 res.json({...result,monthly_scenario:{...bill,scenario_days:days,assumption:'Forecast average day repeated; not a true monthly forecast.'}});
});
app.post('/api/bill/estimate',async(req,res)=>res.json(await ml('POST','/bill',req.body)));
app.post('/api/readings',async(req,res)=>{if(!Array.isArray(req.body)||!req.body.length)bad('Provide a nonempty JSON array of hourly readings');res.json(await ml('POST','/readings',req.body));});
app.post('/api/model/retrain',async(req,res)=>res.json(await ml('POST','/retrain')));
app.post('/api/readings/raw',async(req,res)=>res.json(await ml('POST','/readings/raw',req.body)));
app.get('/api/model/history',async(req,res)=>res.json(await ml('GET','/model/history')));
require('./large_upload_routes')(app);
app.use((req,res)=>res.status(404).json({error:'Route not found'}));
app.use((err,req,res,next)=>{if(err.response)return res.status(err.response.status).json({error:err.response.data.detail || err.response.data});if(err.isAxiosError)return res.status(502).json({error:'Python service unavailable or timed out'});res.status(err.status||500).json({error:err.status?err.message:'Backend error: '+err.message});});
module.exports=app;
