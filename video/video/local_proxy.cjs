// Route unchanged Next.js pages to an isolated real backend, without mocking responses.
const http = require('http');
http.createServer((req,res)=>{
  const api=req.url.startsWith('/backend/');
  const upstream=http.request({hostname:'127.0.0.1',port:api?8001:3000,path:api?req.url.slice(8):req.url,method:req.method,headers:{...req.headers,host:api?'127.0.0.1:8001':'127.0.0.1:3000'}},reply=>{
    res.writeHead(reply.statusCode,reply.headers);reply.pipe(res);
  });
  upstream.on('error',()=>{res.writeHead(502);res.end('Local upstream unavailable');});
  req.pipe(upstream);
}).listen(3001,'127.0.0.1',()=>console.log('Recording proxy 3001 -> Next 3000 / isolated API 8001'));
