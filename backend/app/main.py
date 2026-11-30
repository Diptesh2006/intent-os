from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4
from typing import Any
import json, os, urllib.request, uuid
from pathlib import Path
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

def now(): return datetime.now(timezone.utc).isoformat()
class State(str, Enum):
    DRAFT='DRAFT'; NEEDS_INFORMATION='NEEDS_INFORMATION'; AWAITING_APPROVAL='AWAITING_APPROVAL'; READY_TO_SUBMIT='READY_TO_SUBMIT'; SUBMITTED='SUBMITTED'; ACKNOWLEDGED='ACKNOWLEDGED'; IN_PROGRESS='IN_PROGRESS'; AUTHORITY_MARKED_RESOLVED='AUTHORITY_MARKED_RESOLVED'; AWAITING_USER_VERIFICATION='AWAITING_USER_VERIFICATION'; VERIFICATION_FAILED='VERIFICATION_FAILED'; FOLLOW_UP_REQUIRED='FOLLOW_UP_REQUIRED'; REOPEN_REQUESTED='REOPEN_REQUESTED'; VERIFIED_COMPLETE='VERIFIED_COMPLETE'; PAUSED='PAUSED'; CANCELLED='CANCELLED'
class Location(BaseModel):
    address: str|None=None; landmark: str|None=None; latitude: float|None=None; longitude: float|None=None; confirmed: bool=False
class CompiledIntent(BaseModel):
    intent_type: str='civic_issue_resolution'; title: str; description: str; category: str='streetlight'; location: Location=Field(default_factory=Location); duration: str|None=None; desired_outcome: str; evidence_requirements: list[str]; execution_steps: list[str]; success_conditions: list[str]; follow_up_policy: dict[str,Any]; confidence: float=0; missing_information: list[str]=Field(default_factory=list)
class CompileRequest(BaseModel): transcript: str=Field(min_length=3)
class IntentCreate(BaseModel): transcript: str; structured_intent: CompiledIntent
class Intent(BaseModel):
    id: str; title: str; transcript: str; structured_intent: CompiledIntent; state: State; complaint_reference: str|None=None; evidence: list[dict[str,Any]]=Field(default_factory=list); timeline: list[dict[str,Any]]=Field(default_factory=list); verification: dict[str,Any]|None=None; created_at: str; updated_at: str
intents: dict[str,Intent]={}
DATA_FILE=Path(os.getenv('INTENTOS_DATA_FILE','data/intents.json'))
def save_state():
    DATA_FILE.parent.mkdir(parents=True,exist_ok=True)
    DATA_FILE.write_text(json.dumps({k:v.model_dump(mode='json') for k,v in intents.items()}),encoding='utf-8')
def load_state():
    if not DATA_FILE.exists(): return
    try:
        raw=json.loads(DATA_FILE.read_text(encoding='utf-8'))
        intents.update({k:Intent.model_validate(v) for k,v in raw.items()})
    except (OSError,ValueError):
        intents.clear()
def compile_text(text):
    low=text.lower(); has_location=any(x in low for x in ['near',' at ','road','house','landmark','latitude','longitude']); missing=[] if has_location else ['location']
    if 'photo' not in low and 'picture' not in low: missing.append('initial_photograph')
    duration=next((f'{x} days' for x in low.split() if x.isdigit()),'Not specified')
    return CompiledIntent(title='Repair broken streetlight',description='Streetlight not functioning',category='streetlight' if 'light' in low else 'civic_issue',location=Location(landmark='Near my house' if has_location else None),duration=duration,desired_outcome='Streetlight working at night',evidence_requirements=['initial_photograph','location_confirmation','post_repair_verification'],execution_steps=['collect_information','prepare_complaint','obtain_approval','submit_complaint','monitor_status','verify_resolution'],success_conditions=['citizen_confirms_repair'],follow_up_policy={'enabled':True,'requires_user_approval':True},confidence=.92 if not missing else .72,missing_information=missing)
def compile_with_nrouter(text):
    key=os.getenv('NROUTER_API_KEY')
    if not key: return None
    prompt='Return only JSON with keys title, description, category, duration, landmark, desired_outcome, missing_information. Analyze this civic intention: '+text
    body=json.dumps({'model':os.getenv('NROUTER_MODEL','nrouter/auto'),'temperature':0,'messages':[{'role':'system','content':'You extract structured civic intentions. Never claim completion.'},{'role':'user','content':prompt}]}).encode()
    try:
        req=urllib.request.Request(os.getenv('NROUTER_BASE_URL','https://api.nrouter.ai/v1')+'/chat/completions',data=body,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'})
        with urllib.request.urlopen(req,timeout=12) as response: data=json.loads(response.read())
        raw=data['choices'][0]['message']['content'].strip().replace('```json','').replace('```','').strip(); parsed=json.loads(raw); base=compile_text(text); base.title=parsed.get('title',base.title); base.description=parsed.get('description',base.description); base.category=parsed.get('category',base.category); base.duration=parsed.get('duration',base.duration); base.location.landmark=parsed.get('landmark',base.location.landmark); base.desired_outcome=parsed.get('desired_outcome',base.desired_outcome); base.missing_information=parsed.get('missing_information',base.missing_information); base.confidence=.95; return base
    except Exception: return None
def get(i):
    if i not in intents: raise HTTPException(404,'Intention not found')
    return intents[i]
def transition(item, typ, state, payload=None, source='system'):
    old=item.state; item.state=state; item.updated_at=now(); item.timeline.insert(0,{'event_type':typ,'previous_state':old,'new_state':state,'payload':payload or {},'source':source,'created_at':item.updated_at}); save_state()
app=FastAPI(title='IntentOS ProofLoop API'); app.add_middleware(CORSMiddleware,allow_origins=['*'],allow_methods=['*'],allow_headers=['*'])
@app.get('/api/health')
def health(): return {'status':'ok','mode':'deterministic-demo'}
@app.get('/api/provider-status')
def provider_status():
    configured=bool(os.getenv('NROUTER_API_KEY'))
    return {'ai_provider':'nrouter' if configured else 'deterministic','configured':configured,'model':os.getenv('NROUTER_MODEL','nrouter/auto') if configured else None,'base_url':os.getenv('NROUTER_BASE_URL','https://api.nrouter.ai/v1') if configured else None,'authority':'simulated'}
@app.post('/api/voice/transcribe')
async def transcribe(file: UploadFile=File(...), language: str|None=None):
    data=await file.read()
    if len(data)>25*1024*1024: raise HTTPException(413,'Audio exceeds 25 MB limit')
    if file.content_type not in {'audio/webm','audio/wav','audio/mpeg','audio/mp4','audio/ogg','audio/flac'}: raise HTTPException(415,'Unsupported audio type')
    key=os.getenv('NROUTER_API_KEY')
    if not key: raise HTTPException(503,'Live transcription is not configured')
    boundary='----IntentOS'+uuid.uuid4().hex
    parts=[]
    def field(name,value): return f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
    parts += [field('model',os.getenv('NROUTER_TRANSCRIPTION_MODEL','whisper-1'))]
    if language: parts += [field('language',language)]
    parts += [f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{file.filename or "recording.webm"}"\r\nContent-Type: {file.content_type}\r\n\r\n'.encode()+data+b'\r\n',f'--{boundary}--\r\n'.encode()]
    request=urllib.request.Request(os.getenv('NROUTER_BASE_URL','https://api.nrouter.ai/v1')+'/audio/transcriptions',data=b''.join(parts),headers={'Authorization':'Bearer '+key,'Content-Type':'multipart/form-data; boundary='+boundary})
    try:
        with urllib.request.urlopen(request,timeout=30) as response: result=json.loads(response.read())
        return {'text':result.get('text',''),'provider':'nrouter','model':os.getenv('NROUTER_TRANSCRIPTION_MODEL','whisper-1')}
    except Exception as exc: raise HTTPException(502,'Transcription provider failed') from exc
@app.post('/api/intents/compile',response_model=CompiledIntent)
def compile_intent(r:CompileRequest): return compile_with_nrouter(r.transcript) or compile_text(r.transcript)
@app.post('/api/intents',response_model=Intent)
def create(r:IntentCreate):
    t=now(); item=Intent(id=str(uuid4()),title=r.structured_intent.title,transcript=r.transcript,structured_intent=r.structured_intent,state=State.NEEDS_INFORMATION if r.structured_intent.missing_information else State.AWAITING_APPROVAL,created_at=t,updated_at=t); intents[item.id]=item; transition(item,'INTENT_CREATED',item.state,source='user'); return item
@app.get('/api/intents',response_model=list[Intent])
def list_all(): return list(intents.values())
@app.get('/api/intents/{i}',response_model=Intent)
def detail(i): return get(i)
@app.post('/api/intents/{i}/approve',response_model=Intent)
def approve(i):
    x=get(i)
    if x.state!=State.AWAITING_APPROVAL: raise HTTPException(409,'Intention is not awaiting approval')
    transition(x,'WORKFLOW_APPROVED',State.READY_TO_SUBMIT,source='user'); return x
@app.post('/api/intents/{i}/execute',response_model=Intent)
def execute(i):
    x=get(i)
    if x.state==State.READY_TO_SUBMIT:
        x.complaint_reference=f'DEMO-{datetime.now().strftime("%y%m%d")}-{str(uuid4())[:6].upper()}'; transition(x,'COMPLAINT_SUBMITTED',State.SUBMITTED,{'reference':x.complaint_reference},'demo-authority'); transition(x,'COMPLAINT_ACKNOWLEDGED',State.ACKNOWLEDGED,{'reference':x.complaint_reference},'demo-authority')
    elif x.state==State.REOPEN_REQUESTED: transition(x,'REOPEN_ACCEPTED',State.IN_PROGRESS,source='demo-authority')
    else: raise HTTPException(409,'No executable action for current state')
    return x
@app.post('/api/intents/{i}/verify',response_model=Intent)
def verify(i,confirmed:bool=False):
    x=get(i)
    if confirmed: x.verification={'result':'VERIFIED','authority_status':'RESOLVED','evidence_status':'SUFFICIENT','user_confirmation':'CONFIRMED','reason':'Citizen confirmed the light works after dark','recommended_action':'CLOSE'}; transition(x,'OUTCOME_VERIFIED',State.VERIFIED_COMPLETE,x.verification,'user')
    else: x.verification={'result':'UNVERIFIED','authority_status':'RESOLVED','evidence_status':'INSUFFICIENT','user_confirmation':'REJECTED','reason':'Citizen evidence indicates the streetlight remains dark','recommended_action':'REQUEST_REOPENING'}; transition(x,'VERIFICATION_FAILED',State.FOLLOW_UP_REQUIRED,x.verification,'verification-engine')
    return x
@app.post('/api/intents/{i}/pause',response_model=Intent)
def pause(i):
    x=get(i)
    if x.state in [State.VERIFIED_COMPLETE,State.CANCELLED]: raise HTTPException(409,'Completed or cancelled intentions cannot be paused')
    transition(x,'INTENT_PAUSED',State.PAUSED,source='user'); return x
@app.post('/api/intents/{i}/resume',response_model=Intent)
def resume(i):
    x=get(i)
    if x.state!=State.PAUSED: raise HTTPException(409,'Intention is not paused')
    transition(x,'INTENT_RESUMED',State.AWAITING_APPROVAL,source='user'); return x
@app.post('/api/intents/{i}/cancel',response_model=Intent)
def cancel(i):
    x=get(i)
    if x.state in [State.VERIFIED_COMPLETE,State.CANCELLED]: raise HTTPException(409,'Intention is already closed')
    transition(x,'INTENT_CANCELLED',State.CANCELLED,source='user'); return x
@app.post('/api/intents/{i}/evidence',response_model=Intent)
async def evidence(i,file:UploadFile=File(...),evidence_type:str='follow_up_photograph'):
    x=get(i)
    allowed={'image/jpeg','image/png','application/pdf','audio/webm'}
    if file.content_type not in allowed: raise HTTPException(415,'Unsupported evidence type')
    x.evidence.append({'id':str(uuid4()),'evidence_type':evidence_type,'file_name':file.filename,'content_type':file.content_type,'source':'user','captured_at':now()}); save_state()
    if x.state==State.AWAITING_USER_VERIFICATION: transition(x,'EVIDENCE_UPLOADED',State.VERIFICATION_FAILED,{'reason':'New evidence indicates the issue remains unresolved'},'user')
    return x
@app.post('/api/intents/{i}/follow-up',response_model=Intent)
def follow(i):
    x=get(i)
    if x.state!=State.FOLLOW_UP_REQUIRED: raise HTTPException(409,'No follow-up is required')
    transition(x,'REOPENING_APPROVED',State.REOPEN_REQUESTED,{'reason':'Official resolution conflicted with citizen evidence'},'user'); return x
@app.post('/api/demo/authority-events',response_model=Intent)
def authority(i: str|None=None, intent_id: str|None=None, event_name: str='false_resolution'):
    i = i or intent_id
    if not i: raise HTTPException(422,'intent id is required')
    x=get(i)
    if event_name=='false_resolution' and x.state in [State.ACKNOWLEDGED,State.IN_PROGRESS]: transition(x,'AUTHORITY_MARKED_RESOLVED',State.AWAITING_USER_VERIFICATION,{'evidence':'inconsistent','note':'Resolution photo is too dark to verify'},'demo-authority')
    elif event_name=='final_repair' and x.state in [State.REOPEN_REQUESTED,State.IN_PROGRESS]: transition(x,'AUTHORITY_MARKED_REPAIRED',State.AWAITING_USER_VERIFICATION,{'evidence':'new authority photo'},'demo-authority')
    else: raise HTTPException(409,'Authority event is not valid for current state')
    return x
@app.post('/api/demo/reset',response_model=Intent)
def reset():
    intents.clear(); c=compile_text('There is a streetlight near my house that has not been working for five days. photo attached'); c.location.confirmed=True; t=now(); x=Intent(id='demo-streetlight',title=c.title,transcript='There is a streetlight near my house that has not been working for five days.',structured_intent=c,state=State.AWAITING_APPROVAL,evidence=[{'evidence_type':'initial_photograph','file_name':'streetlight-before.jpg','source':'user','captured_at':t}],timeline=[],created_at=t,updated_at=t); transition(x,'DEMO_SCENARIO_READY',x.state,source='demo'); intents[x.id]=x; save_state(); return x
@app.on_event('startup')
def seed():
    load_state()
    if not intents: reset()
