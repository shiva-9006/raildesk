const cdn='https://cdn.jsdelivr.net/pyodide/v0.27.7/full/';
importScripts(cdn+'pyodide.js');
async function load(){
  const py=await loadPyodide({indexURL:cdn});
  const files=['reservations.py','app.py','schema.sql','wheels.json'];
  await Promise.all([py.loadPackage(['sqlite3','hashlib','markupsafe']),...files.map(async path=>{
    const r=await fetch(path);
    if(!r.ok)throw Error('Failed to load '+path);
    py.FS.writeFile(path,await r.text());
  })]);
  const wheels=JSON.parse(py.FS.readFile('wheels.json',{encoding:'utf8'}));
  await Promise.all(wheels.map(async url=>{
    const r=await fetch(url);
    if(!r.ok)throw Error('Cannot load Flask dependencies');
    py.unpackArchive(await r.arrayBuffer(),'zip',{extractDir:'.'});
  }));
  py.runPython(`
import json
from app import app,db
client=app.test_client()
with app.app_context():
    for name in ('Asha','Ravi','Neha','Operator'):
        db().execute('INSERT INTO users(username,admin) VALUES (?,?)',(name,int(name=='Operator')))

def request_demo(payload):
    req=json.loads(payload)
    if req['url']=='/api/auth/profile':
        with client.session_transaction() as session:
            session['uid']=int(json.loads(req['body'])['user'])
        res=client.get('/api/me')
    else:
        res=client.open(req['url'],method=req['method'],json=json.loads(req['body']))
    return json.dumps(dict(body=res.get_data(as_text=True),status=res.status_code))
  `);
  const call=py.globals.get('request_demo');
  self.onmessage=({data})=>{
    try{postMessage({id:data.id,...JSON.parse(call(JSON.stringify(data)))});}
    catch(e){postMessage({id:data.id,error:String(e)});}
  };
  postMessage({ready:true});
}
load().catch(e=>postMessage({fatal:'Demo failed to start. '+String(e)}));
