const axios = require('axios');
const client = axios.create({baseURL:process.env.ML_SERVICE_URL || 'http://127.0.0.1:8000',timeout:120000});
async function ml(method,url,data){return (await client.request({method,url,data})).data;}
module.exports = ml;
