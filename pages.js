// Browser-only demo. Keep the Flask test client and SQLite inside a dedicated worker.
let sequence=0;
const jobs=new Map();
const worker=new Worker('worker.js');
const ready=new Promise((resolve,reject)=>{
  worker.onerror=()=>reject(Error('Cannot load the demo. Reload to retry.'));
  worker.onmessage=({data})=>{
    if(data.ready) return resolve();
    if(data.fatal) return reject(Error(data.fatal));
    const job=jobs.get(data.id);
    if(!job)return;
    jobs.delete(data.id);
    if(data.error)job.reject(Error(data.error));
    else job.resolve(new Response(data.body,{status:data.status}));
  };
});
const network=window.fetch.bind(window);
window.fetch=async (url,options={})=>{
  if(typeof url!=='string'||!url.startsWith('/api/'))return network(url,options);
  await ready;
  return new Promise((resolve,reject)=>{
    const id=++sequence;
    jobs.set(id,{resolve,reject});
    worker.postMessage({id,url,method:options.method||'GET',body:options.body||'{}'});
  });
};
ready.then(()=>$('loading').remove(),e=>$('loading').textContent=e.message);
