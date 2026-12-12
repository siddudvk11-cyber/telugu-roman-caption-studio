import os, uuid, subprocess
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi import Request
from openai import OpenAI

app = FastAPI(title='Telugu Roman Caption Studio')
BASE = Path('/tmp/telugu_caption_jobs'); BASE.mkdir(exist_ok=True)
templates = Jinja2Templates(directory='templates')

# Basic Telugu-script to Roman-Telugu transliteration. Review output for names/slang.
MAP = {'అ':'a','ఆ':'aa','ఇ':'i','ఈ':'ee','ఉ':'u','ఊ':'oo','ఋ':'ru','ఎ':'e','ఏ':'e','ఐ':'ai','ఒ':'o','ఓ':'o','ఔ':'au','క':'ka','ఖ':'kha','గ':'ga','ఘ':'gha','ఙ':'nga','చ':'cha','ఛ':'chha','జ':'ja','ఝ':'jha','ఞ':'nya','ట':'ta','ఠ':'tha','డ':'da','ఢ':'dha','ణ':'na','త':'tha','థ':'thha','ద':'da','ధ':'dha','న':'na','ప':'pa','ఫ':'pha','బ':'ba','భ':'bha','మ':'ma','య':'ya','ర':'ra','ల':'la','వ':'va','శ':'sha','ష':'sha','స':'sa','హ':'ha','ళ':'la','క్ష':'ksha','ఱ':'ra','ం':'m','ః':'h','్':''}
VOWELS={'ా':'aa','ి':'i','ీ':'ee','ు':'u','ూ':'oo','ృ':'ru','ె':'e','ే':'e','ై':'ai','ొ':'o','ో':'o','ౌ':'au','ం':'m','ః':'h'}

def romanize(s):
    out=''; i=0
    while i < len(s):
        ch=s[i]
        if ch in MAP:
            base=MAP[ch]
            if i+1<len(s) and s[i+1]=='్': out+=base[:-1] if base.endswith('a') else base; i+=2; continue
            if i+1<len(s) and s[i+1] in VOWELS:
                vowel=VOWELS[s[i+1]]
                if base.endswith('a'): base=base[:-1]
                out+=base+vowel; i+=2; continue
            out+=base; i+=1; continue
        if ch in VOWELS: out+=VOWELS[ch]
        else: out+=ch
        i+=1
    return out

def srt_time(sec):
    ms=int(sec*1000); h=ms//3600000; ms%=3600000; m=ms//60000; ms%=60000; s=ms//1000; ms%=1000
    return f'{h:02}:{m:02}:{s:02},{ms:03}'

@app.get('/', response_class=HTMLResponse)
def home(request: Request): return templates.TemplateResponse('index.html', {'request':request})

@app.post('/process')
async def process(video: UploadFile = File(...)):
    if not video.filename or not video.filename.lower().endswith(('.mp4','.mov','.m4v','.webm')):
        raise HTTPException(400,'Please upload an MP4, MOV, M4V or WebM video.')
    key=os.getenv('OPENAI_API_KEY')
    if not key: raise HTTPException(500,'The website owner must add the OpenAI API key in hosting settings.')
    job=BASE/uuid.uuid4().hex; job.mkdir()
    src=job/'input.mp4'; audio=job/'audio.mp3'; srt=job/'captions.srt'; out=job/'captioned_video.mp4'
    data=await video.read()
    if len(data)>200*1024*1024: raise HTTPException(413,'Video must be smaller than 200 MB.')
    src.write_bytes(data)
    try:
        subprocess.run(['ffmpeg','-y','-i',str(src),'-vn','-ac','1','-ar','16000','-b:a','64k',str(audio)],check=True,capture_output=True)
        client=OpenAI(api_key=key)
        with audio.open('rb') as f:
            tr=client.audio.transcriptions.create(model='gpt-4o-mini-transcribe',file=f,prompt='Transcribe the spoken Telugu exactly in Telugu script. Do not translate it into English.')
        text=tr.text.strip()
        # This first version estimates caption timing across the full clip; review before publishing.
        probe=subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','default=noprint_wrappers=1:nokey=1',str(src)],capture_output=True,text=True,check=True)
        duration=max(float(probe.stdout.strip()),1.0)
        words=text.split(); chunks=[' '.join(words[i:i+7]) for i in range(0,len(words),7)] or [text]
        lines=[]; n=len(chunks)
        for i,chunk in enumerate(chunks):
            start=duration*i/n; end=duration*(i+1)/n
            lines.append(f'{i+1}\n{srt_time(start)} --> {srt_time(end)}\n{romanize(chunk)}\n')
        srt.write_text('\n'.join(lines),encoding='utf-8')
        subprocess.run(['ffmpeg','-y','-i',str(src),'-vf',f"subtitles={srt.as_posix()}",' -c:a'.strip(),'copy',str(out)],check=True,capture_output=True)
    except subprocess.CalledProcessError as e:
        raise HTTPException(500,'Video processing failed. Try a shorter MP4 video.') from e
    except Exception as e:
        raise HTTPException(500,f'Processing failed: {str(e)}') from e
    return {'message':'Done','roman_telugu_text':romanize(text),'srt_url':f'/download/{job.name}/srt','mp4_url':f'/download/{job.name}/mp4'}

@app.get('/download/{job_id}/{kind}')
def download(job_id:str,kind:str):
    if kind not in ('srt','mp4'): raise HTTPException(404)
    path=BASE/job_id/('captions.srt' if kind=='srt' else 'captioned_video.mp4')
    if not path.exists(): raise HTTPException(404)
    return FileResponse(path,filename='roman_telugu_captions.srt' if kind=='srt' else 'roman_telugu_captioned.mp4')
