require('dotenv').config({path:require('path').join(__dirname,'.env')});
const app = require('./src/app');
app.listen(Number(process.env.PORT || 5000), '127.0.0.1', () => console.log('Home-Solar backend ready'));
