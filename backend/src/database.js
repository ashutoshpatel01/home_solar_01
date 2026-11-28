const {Pool} = require('pg');
const path = require('path');
const fs = require('fs');
const dotenv = require('dotenv');
const config = dotenv.parse(fs.readFileSync(path.resolve(__dirname,'../../.env')));
for(const k of ['DB_HOST','DB_PORT','DB_NAME','DB_USER','DB_PASSWORD']) {
  if(!config[k]) throw new Error('Missing root .env setting: '+k);
}
const pool = new Pool({host:config.DB_HOST,port:Number(config.DB_PORT),database:config.DB_NAME,user:config.DB_USER,password:config.DB_PASSWORD,options:'-c timezone=Asia/Kolkata -c search_path=public',connectionTimeoutMillis:10000});
pool.on('error', e=>console.error('PostgreSQL idle connection error:',e.message));
function ist(date){return new Date(date.getTime()+19800000).toISOString().replace('.000Z','+05:30').replace('Z','+05:30');}
async function read(sql,...params){
  const result=await pool.query(sql,params);
  return result.rows.map(r=>({...r,...(r.timestamp instanceof Date?{timestamp:ist(r.timestamp)}:{})}));
}
module.exports=read;
