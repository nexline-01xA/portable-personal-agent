"""User-authored contacts, tasks and memory, isolated from credentials."""
import json
import sqlite3
import time
import uuid
from contextlib import closing

class Personal:
    def __init__(self,path):
        self.path=str(path)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS personal_items (id TEXT PRIMARY KEY, kind TEXT, name TEXT, body TEXT, created REAL)')
    def items(self,kind):
        with closing(sqlite3.connect(self.path)) as db:
            return [dict(id=r[0],name=r[1],**json.loads(r[2]),created=r[3]) for r in db.execute('SELECT id,name,body,created FROM personal_items WHERE kind=? ORDER BY created DESC LIMIT 200',(kind,))]
    def save(self,kind,name,body):
        if kind not in {'contact','task','memory'}:raise ValueError('Unknown personal item')
        if not isinstance(name,str) or not name.strip() or len(name)>200:raise ValueError('Use a name or short title (up to 200 characters)')
        name=name.strip()
        with closing(sqlite3.connect(self.path)) as db,db:
            if kind=='contact' and db.execute('SELECT 1 FROM personal_items WHERE kind=? AND name=? COLLATE NOCASE',(kind,name)).fetchone():raise ValueError('That contact name already exists. Use a distinct name.')
            if db.execute('SELECT COUNT(*) FROM personal_items WHERE kind=?',(kind,)).fetchone()[0]>=200:raise ValueError('Personal item limit reached')
            item={'id':uuid.uuid4().hex,'kind':kind,'name':name,**body,'created':time.time()}
            db.execute('INSERT INTO personal_items VALUES (?,?,?,?,?)',(item['id'],kind,name,json.dumps(body),item['created']))
        return item
    def contact(self,name):
        matches=[c for c in self.items('contact') if c['name'].casefold()==name.strip().casefold()]
        return matches[0] if len(matches)==1 else None
    def complete_task(self,identifier):
        matches=[t for t in self.items('task') if t['id']==identifier or t['name'].casefold()==identifier.casefold()]
        if len(matches)!=1:raise ValueError('Choose one exact task from Personal workspace')
        item=matches[0];body={k:v for k,v in item.items() if k not in {'id','name','created'}};body['done']=True
        with closing(sqlite3.connect(self.path)) as db,db:db.execute('UPDATE personal_items SET body=? WHERE id=?',(json.dumps(body),item['id']))
        return {'message':'Completed task: '+item['name']}
    def preference(self,key,value):
        if key not in {'name','role','language','reply_style'}:raise ValueError('Unknown preference')
        value=value.strip()
        if not value or len(value)>200:raise ValueError('Use a preference up to 200 characters')
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('DELETE FROM personal_items WHERE kind=? AND name=?',('preference',key))
            db.execute('INSERT INTO personal_items VALUES (?,?,?,?,?)',(uuid.uuid4().hex,'preference',key,json.dumps({'value':value}),time.time()))
        return {'message':'Saved '+key.replace('_',' ')+': '+value}
    def preferences(self):return {x['name']:x['value'] for x in self.items('preference')}
    def forget_memory(self,name):
        with closing(sqlite3.connect(self.path)) as db,db:
            row=db.execute('SELECT id FROM personal_items WHERE kind=? AND name=? COLLATE NOCASE',('memory',name)).fetchall()
            if not row:raise ValueError('No saved memory matches that exact text')
            db.execute('DELETE FROM personal_items WHERE kind=? AND name=? COLLATE NOCASE',('memory',name))
        return {'message':'Forgot: '+name}
    def snapshot(self):return {kind:self.items(kind) for kind in ['contact','task','memory']} | {'preferences':self.preferences()}
