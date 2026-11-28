const http = require('node:http');
const axios = require('axios');
module.exports = function registerLargeUploads(app) {
  const base = process.env.ML_SERVICE_URL || 'http://127.0.0.1:8000';
  const client = axios.create({baseURL: base, timeout: 900000});
  app.post('/api/readings/large/session', async (req,res) => {
    res.json((await client.post('/readings/large/session')).data);
  });
  app.put('/api/readings/large/:token/:kind', (req,res) => {
    const {token,kind}=req.params;
    if(!/^[0-9a-f]{32}$/.test(token)||!['electricity','weather'].includes(kind)) return res.status(400).json({error:'Invalid upload ID or kind'});
    const max=1024*1024*1024;
    if(Number(req.headers['content-length'])>max) return res.status(413).json({error:'CSV exceeds 1 GiB'});
    const headers={'content-type':'application/octet-stream'};
    if(req.headers['content-length']) headers['content-length']=req.headers['content-length'];
    const upstream=http.request(new URL(`/readings/large/${token}/${kind}`,base),{method:'PUT',headers},r=>{
      res.status(r.statusCode);res.set('Content-Type',r.headers['content-type']||'application/json');r.pipe(res);
    });
    upstream.setTimeout(900000,()=>upstream.destroy(new Error('Upload timed out')));
    upstream.on('error',err=>{if(!res.headersSent)res.status(502).json({error:err.message});else res.destroy();});
    req.on('aborted',()=>upstream.destroy());
    res.on('close',()=>{if(!res.writableEnded)upstream.destroy();});
    req.pipe(upstream);
  });
  app.post('/api/readings/large/process', async(req,res)=>{
    res.json((await client.post('/readings/large/process',req.body)).data);
  });
};
