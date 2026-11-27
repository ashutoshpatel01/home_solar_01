const Database = require('better-sqlite3');
const path = require('path');
function read(sql, ...params){
  const db = new Database(path.resolve(__dirname,'..',process.env.DATABASE_PATH || '../database/homesolar.db'),{readonly:true,fileMustExist:true});
  try{return db.prepare(sql).all(...params);} finally{db.close();}
}
module.exports = read;
