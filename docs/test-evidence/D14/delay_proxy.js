// Delay proxy: holds POST /api/auth/logout for the number of ms in /tmp/d14/delay; if the browser
// closes the connection meanwhile the request is dropped (as nginx does by default).
const http=require('http'),fs=require('fs');
http.createServer((req,res)=>{
  let d=0; try{d=Number(fs.readFileSync('/tmp/d14/delay','utf8'))||0}catch{}
  console.log(Date.now(),'REQ',req.method,req.url); let gone=false; res.on('close',()=>{ if(!res.writableEnded){ gone=true; console.log(Date.now(),'CLIENT-GONE',req.url);} });
  const go=()=>{
    if(gone){console.log(Date.now(),'DROPPED',req.url);return;} console.log(Date.now(),'FWD',req.url);
    const p=http.request({host:'127.0.0.1',port:18001,path:req.url,method:req.method,headers:req.headers},r=>{res.writeHead(r.statusCode,r.headers);r.pipe(res)});
    p.on('error',()=>{res.statusCode=502;res.end()}); req.pipe(p);
  };
  if(req.url.includes('/auth/logout')&&d>0) setTimeout(go,d); else go();
}).listen(18002);
