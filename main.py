from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from datetime import datetime
from midiutil import MIDIFile
import subprocess, os, random, json, re

app = FastAPI()
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
TEMPLATE_DIR = os.path.join(BASE_DIR, "templates")
OUTPUT_FOLDER = os.path.join(STATIC_DIR, "output")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=TEMPLATE_DIR)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)
SOUNDFONT = os.path.join(BASE_DIR, "soundfont.sf2")

# ===== DATA =====
GENRE_INSTRUMENTS = {
    "Pop":{"melody":0,"pad":88,"bass":33},
    "Rock":{"melody":29,"pad":30,"bass":34},
    "Jazz":{"melody":65,"pad":4,"bass":32},
    "Electronic":{"melody":81,"pad":89,"bass":38},
    "Lo-Fi":{"melody":11,"pad":88,"bass":32},
    "Classical":{"melody":40,"pad":48,"bass":42},
}
KEY_OFFSETS = {"C":0,"C#":1,"D":2,"D#":3,"E":4,"F":5,"F#":6,"G":7,"G#":8,"A":9,"A#":10,"B":11}
NOTE_NAMES = ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"]

MOOD_SCALES = {
    "Happy":[0,2,4,5,7,9,11,12],"Sad":[0,2,3,5,7,8,10,12],
    "Energetic":[0,2,4,6,7,9,11,12],"Calm":[0,2,4,7,9,12],
    "Dreamy":[0,2,3,7,9,12],"Dark":[0,1,3,5,6,8,10,12],
    "Hopeful":[0,2,4,5,7,9,11,12,14,16],"Mysterious":[0,1,4,5,7,8,11,12],
}
MOOD_SCALE_NAMES = {
    "Happy":"Major","Sad":"Natural Minor","Energetic":"Lydian","Calm":"Pentatonic",
    "Dreamy":"Minor Pentatonic","Dark":"Phrygian","Hopeful":"Major Ext.","Mysterious":"Harmonic Minor",
}
DRUM_PATTERNS = {
    "Pop":[(36,0.0),(42,0.5),(38,1.0),(42,1.5),(36,2.0),(42,2.5),(38,3.0),(42,3.5)],
    "Rock":[(36,0.0),(36,0.5),(38,1.0),(36,1.5),(36,2.0),(49,2.5),(38,3.0),(49,3.5)],
    "Jazz":[(51,0.0),(51,0.75),(51,1.5),(44,2.0),(51,2.5),(51,3.0),(51,3.5),(44,3.75)],
    "Electronic":[(36,0.0),(42,0.25),(42,0.5),(36,0.75),(38,1.0),(42,1.25),(36,1.5),(42,1.75),(36,2.0),(42,2.25),(42,2.5),(36,2.75),(38,3.0),(42,3.25),(42,3.5),(42,3.75)],
    "Lo-Fi":[(36,0.0),(42,1.0),(38,1.5),(42,2.5),(36,3.0),(42,3.5)],
    "Classical":[(0,0.0)],
}
CHORD_PROGRESSIONS = {
    "Happy":[[0,4,7],[5,9,12],[7,11,14],[0,4,7]],
    "Sad":[[0,3,7],[5,8,12],[3,7,10],[0,3,7]],
    "Energetic":[[0,4,7],[7,11,14],[5,9,12],[0,4,7]],
    "Calm":[[0,4,7],[4,7,11],[5,9,12],[0,4,7]],
    "Dreamy":[[0,4,7],[4,7,11],[5,8,12],[0,4,7]],
    "Dark":[[0,3,7],[1,5,8],[3,7,10],[0,3,7]],
    "Hopeful":[[0,4,7],[5,9,12],[4,7,11],[0,4,7]],
    "Mysterious":[[0,3,7],[1,4,8],[7,11,14],[0,3,7]],
}

# ===== FAMILY CHORDS (diatonic chords for each scale degree) =====
FAMILY_CHORDS = {
    "Happy": [
        {"numeral":"I","name":"C","quality":"Major","notes":"C E G"},
        {"numeral":"ii","name":"Dm","quality":"Minor","notes":"D F A"},
        {"numeral":"iii","name":"Em","quality":"Minor","notes":"E G B"},
        {"numeral":"IV","name":"F","quality":"Major","notes":"F A C"},
        {"numeral":"V","name":"G","quality":"Major","notes":"G B D"},
        {"numeral":"vi","name":"Am","quality":"Minor","notes":"A C E"},
        {"numeral":"vii°","name":"Bdim","quality":"Dim","notes":"B D F"},
    ],
    "Sad": [
        {"numeral":"i","name":"Cm","quality":"Minor","notes":"C Eb G"},
        {"numeral":"ii°","name":"Ddim","quality":"Dim","notes":"D F Ab"},
        {"numeral":"III","name":"Eb","quality":"Major","notes":"Eb G Bb"},
        {"numeral":"iv","name":"Fm","quality":"Minor","notes":"F Ab C"},
        {"numeral":"v","name":"Gm","quality":"Minor","notes":"G Bb D"},
        {"numeral":"VI","name":"Ab","quality":"Major","notes":"Ab C Eb"},
        {"numeral":"VII","name":"Bb","quality":"Major","notes":"Bb D F"},
    ],
    "Energetic": [
        {"numeral":"I","name":"C","quality":"Major","notes":"C E G"},
        {"numeral":"II","name":"D","quality":"Major","notes":"D F# A"},
        {"numeral":"iii","name":"Em","quality":"Minor","notes":"E G B"},
        {"numeral":"#iv°","name":"F#dim","quality":"Dim","notes":"F# A C"},
        {"numeral":"V","name":"G","quality":"Major","notes":"G B D"},
        {"numeral":"vi","name":"Am","quality":"Minor","notes":"A C E"},
        {"numeral":"vii","name":"Bm","quality":"Minor","notes":"B D F#"},
    ],
    "Calm": [
        {"numeral":"I","name":"C","quality":"Major","notes":"C E G"},
        {"numeral":"ii","name":"Dm","quality":"Minor","notes":"D F A"},
        {"numeral":"IV","name":"F","quality":"Major","notes":"F A C"},
        {"numeral":"V","name":"G","quality":"Major","notes":"G B D"},
        {"numeral":"vi","name":"Am","quality":"Minor","notes":"A C E"},
    ],
    "Dark": [
        {"numeral":"i","name":"Cm","quality":"Minor","notes":"C Eb G"},
        {"numeral":"bII","name":"Db","quality":"Major","notes":"Db F Ab"},
        {"numeral":"III","name":"Eb","quality":"Major","notes":"Eb G Bb"},
        {"numeral":"iv","name":"Fm","quality":"Minor","notes":"F Ab C"},
        {"numeral":"v","name":"Gm","quality":"Minor","notes":"G Bb D"},
        {"numeral":"bVI","name":"Ab","quality":"Major","notes":"Ab C Eb"},
        {"numeral":"bVII","name":"Bb","quality":"Major","notes":"Bb D F"},
    ],
    "Dreamy": [
        {"numeral":"i","name":"Cm","quality":"Minor","notes":"C Eb G"},
        {"numeral":"III","name":"Eb","quality":"Major","notes":"Eb G Bb"},
        {"numeral":"IV","name":"F","quality":"Major","notes":"F Ab C"},
        {"numeral":"v","name":"Gm","quality":"Minor","notes":"G Bb D"},
        {"numeral":"VII","name":"Bb","quality":"Major","notes":"Bb D F"},
    ],
    "Hopeful": [
        {"numeral":"I","name":"C","quality":"Major","notes":"C E G"},
        {"numeral":"ii","name":"Dm","quality":"Minor","notes":"D F A"},
        {"numeral":"iii","name":"Em","quality":"Minor","notes":"E G B"},
        {"numeral":"IV","name":"F","quality":"Major","notes":"F A C"},
        {"numeral":"V","name":"G","quality":"Major","notes":"G B D"},
        {"numeral":"vi","name":"Am","quality":"Minor","notes":"A C E"},
        {"numeral":"vii°","name":"Bdim","quality":"Dim","notes":"B D F"},
    ],
    "Mysterious": [
        {"numeral":"i","name":"Cm","quality":"Minor","notes":"C Eb G"},
        {"numeral":"bII","name":"Db","quality":"Major","notes":"Db F Ab"},
        {"numeral":"III+","name":"Eb+","quality":"Aug","notes":"Eb G B"},
        {"numeral":"iv","name":"Fm","quality":"Minor","notes":"F Ab C"},
        {"numeral":"V","name":"G","quality":"Major","notes":"G B D"},
        {"numeral":"bVI","name":"Ab","quality":"Major","notes":"Ab C Eb"},
        {"numeral":"vii°","name":"Bdim","quality":"Dim","notes":"B D F"},
    ],
}

# ===== USE-CASE PRESETS =====
USE_CASE_PRESETS = {
    "instagram": {"mood":"Energetic","genre":"Pop","tempo":110,"style":"Complex","duration":8},
    "youtube": {"mood":"Happy","genre":"Pop","tempo":120,"style":"Simple","duration":32},
    "podcast": {"mood":"Calm","genre":"Lo-Fi","tempo":85,"style":"Simple","duration":48},
    "gaming": {"mood":"Energetic","genre":"Electronic","tempo":140,"style":"Complex","duration":16},
    "study": {"mood":"Calm","genre":"Lo-Fi","tempo":75,"style":"Simple","duration":48},
    "cinematic": {"mood":"Mysterious","genre":"Classical","tempo":90,"style":"Complex","duration":32},
    "workout": {"mood":"Energetic","genre":"Rock","tempo":150,"style":"Complex","duration":32},
    "chill": {"mood":"Dreamy","genre":"Lo-Fi","tempo":80,"style":"Simple","duration":32},
}

# ===== AI PROMPT PARSER =====
def parse_prompt(prompt):
    """Parse a natural language prompt into music parameters"""
    prompt_lower = prompt.lower()
    # Detect mood
    mood = "Happy"
    mood_keywords = {
        "Happy":["happy","joyful","upbeat","cheerful","bright","fun","positive","celebration"],
        "Sad":["sad","melancholy","emotional","heartbreak","crying","sorrow","lonely","grief"],
        "Energetic":["energetic","fast","intense","power","pump","hype","aggressive","wild"],
        "Calm":["calm","peaceful","relaxing","gentle","soft","ambient","meditation","sleep"],
        "Dreamy":["dreamy","ethereal","floating","space","cosmic","atmospheric","cloud"],
        "Dark":["dark","sinister","eerie","horror","creepy","tension","suspense","villain"],
        "Hopeful":["hopeful","inspiring","uplifting","motivational","sunrise","dawn","believe"],
        "Mysterious":["mysterious","enigma","puzzle","detective","secret","hidden","magic"],
    }
    for m, keywords in mood_keywords.items():
        if any(k in prompt_lower for k in keywords):
            mood = m
            break

    # Detect genre
    genre = "Pop"
    genre_keywords = {
        "Pop":["pop","mainstream","radio"],
        "Rock":["rock","guitar","metal","punk","grunge"],
        "Jazz":["jazz","swing","blues","smooth","sax"],
        "Electronic":["electronic","edm","synth","techno","house","trance","dubstep"],
        "Lo-Fi":["lofi","lo-fi","chill","beats","hip hop","hiphop","study"],
        "Classical":["classical","orchestra","piano","violin","cinematic","film","movie"],
    }
    for g, keywords in genre_keywords.items():
        if any(k in prompt_lower for k in keywords):
            genre = g
            break

    # Detect tempo hints
    tempo = 120
    if any(w in prompt_lower for w in ["slow","gentle","ambient","calm","relaxing"]):
        tempo = random.randint(70, 90)
    elif any(w in prompt_lower for w in ["medium","moderate","walking"]):
        tempo = random.randint(100, 120)
    elif any(w in prompt_lower for w in ["fast","quick","energetic","intense","pump"]):
        tempo = random.randint(130, 160)
    # Check for explicit BPM
    bpm_match = re.search(r'(\d{2,3})\s*bpm', prompt_lower)
    if bpm_match:
        tempo = max(40, min(220, int(bpm_match.group(1))))

    style = "Complex" if any(w in prompt_lower for w in ["complex","varied","dynamic","intricate"]) else "Simple"

    return {"mood":mood,"genre":genre,"tempo":tempo,"style":style}


# ===== LYRICS =====
LYRICS_DB = {
    "Happy":["Dancing in the golden light, everything feels right","Sunshine on my shoulders, warming up my soul","Every step I take leads me to a brighter day","Laughing like we used to, underneath the stars","Colors paint the sky tonight, we're alive","Spinning 'round in circles, joy is all I know","Open up the windows, let the music in","We're running through the fields of gold"],
    "Sad":["Raindrops trace the window like the tears I hide","Empty rooms echo with the words we never said","Fading photographs remind me of what we had","The night is cold without you here beside me","Shadows dance where love once lived and breathed","I'm holding onto memories that slip like sand","Letters left unwritten, feelings left unsaid","Time moves on but my heart stays behind"],
    "Energetic":["We're on fire, nothing can stop us now","Lightning in our veins, thunder in our hearts","Push it to the limit, break through every wall","We own the night, the city's ours to take","Faster, louder, stronger — never backing down","Electric pulse is running through my bones","Rise up from the ashes, born to chase the flame","No fear, no limits, just the rush of being alive"],
    "Calm":["Breathe in the stillness of the morning air","Waves whisper secrets to the sandy shore","Floating through the clouds in peaceful reverie","Stars align in silence, painting paths of light","Let the world slow down, just for a moment here","Soft winds carry melodies through autumn leaves","The river flows with patience, never in a rush","Close your eyes and drift into the sound"],
    "Dreamy":["Velvet skies unfold above this sleeping town","Lost between the real and the imagined","Moonbeams weave through curtains made of mist","The universe is humming lullabies for us","Somewhere between waking and the world of dreams","Stardust settles softly on my open palms","Time dissolves like sugar in the morning tea","Every dream I dream leads back to you"],
    "Dark":["Shadows creep along the walls of my cathedral","The void is calling, echoes never fade","Beneath the surface, something stirs awake","I walk alone through corridors of stone","The darkness isn't empty — it's alive","Broken mirrors show a thousand fractured truths","Descending deeper into the unknown abyss","The silence screams louder than the thunder"],
    "Hopeful":["Tomorrow holds a promise wrapped in morning light","Through the storm, I see the sun breaking through","Every ending writes the start of something new","Holding on to faith when the road gets long","Even winter knows that spring is on its way","A single spark can light a thousand fires","The dawn is coming, I can feel it in the air","We'll find our way back home"],
    "Mysterious":["Whispers in the fog reveal forgotten names","Behind the locked door, a melody awaits","The labyrinth shifts with every careful step","Who left these notes scattered in the dark?","The clock strikes thirteen in a room with no walls","Follow the sound — it knows where you belong","The map is written in a language made of stars","Something old remembers, something new begins"],
}

# ===== MUSIC ENGINE (core unchanged) =====
def markov_melody(seed_scale, length=16):
    transitions = {}
    for i in range(len(seed_scale)-2):
        key=(seed_scale[i],seed_scale[i+1])
        transitions.setdefault(key,[]).append(seed_scale[i+2])
    fallback = {}
    for i in range(len(seed_scale)-1):
        fallback.setdefault(seed_scale[i],[]).append(seed_scale[i+1])
    if len(seed_scale)<2: return seed_scale*length
    idx=random.randint(0,len(seed_scale)-2)
    melody=[seed_scale[idx],seed_scale[idx+1]]
    for _ in range(length-2):
        k=(melody[-2],melody[-1])
        if k in transitions: n=random.choice(transitions[k])
        elif melody[-1] in fallback: n=random.choice(fallback[melody[-1]])
        else: n=random.choice(seed_scale)
        melody.append(n)
    return melody

def style_pattern(notes, style):
    pattern=[];time=0.0
    if style=="Complex":
        for i,note in enumerate(notes):
            d=random.choice([0.25,0.5,0.5,0.75,1.0,1.5]);v=random.randint(65,110)
            if random.random()<0.1: time+=0.25
            pattern.append((note,time,d,v));time+=d
    elif style=="Swing":
        for i,note in enumerate(notes):
            d=0.75 if i%2==0 else 0.5;v=random.randint(70,95)
            pattern.append((note,time,d,v));time+=d
    else:
        for note in notes: pattern.append((note,time,1,80));time+=1
    return pattern

def generate_notes(mood,key="C",length=16):
    base=60+KEY_OFFSETS.get(key,0)
    intervals=MOOD_SCALES.get(mood,MOOD_SCALES["Happy"])
    return markov_melody([base+i for i in intervals],length)

def generate_stem_midi(notes,base_path,tempo,style,genre,mood,key="C"):
    instruments=GENRE_INSTRUMENTS.get(genre,GENRE_INSTRUMENTS["Pop"])
    mp=style_pattern(notes,style);base_note=60+KEY_OFFSETS.get(key,0)
    chords=CHORD_PROGRESSIONS.get(mood,CHORD_PROGRESSIONS["Happy"])
    total=mp[-1][1]+mp[-1][2] if mp else 16
    stems={}
    # Melody
    m=MIDIFile(1);m.addTrackName(0,0,"Melody");m.addTempo(0,0,tempo);m.addProgramChange(0,0,0,instruments["melody"])
    for n,t,d,v in mp: m.addNote(0,0,n,t,d,v)
    stems["melody"]=m
    # Chords
    c=MIDIFile(1);c.addTrackName(0,0,"Chords");c.addTempo(0,0,tempo);c.addProgramChange(0,0,0,instruments["pad"])
    cd=total/len(chords) if chords else 4;reps=int(total/(len(chords)*cd))+1
    for rep in range(reps):
        for i,ci in enumerate(chords):
            ct=rep*len(chords)*cd+i*cd
            if ct>=total:break
            for iv in ci: c.addNote(0,0,base_note-12+iv,ct,cd,random.randint(45,65))
    stems["chords"]=c
    # Bass
    b=MIDIFile(1);b.addTrackName(0,0,"Bass");b.addTempo(0,0,tempo);b.addProgramChange(0,0,0,instruments["bass"])
    for n,t,d,v in mp:
        bn=n-24 if n-24>=24 else n-12
        b.addNote(0,0,bn,t,d,int(v*0.75))
    stems["bass"]=b
    # Drums
    dr=MIDIFile(1);dr.addTrackName(0,0,"Drums");dr.addTempo(0,0,tempo)
    dp=DRUM_PATTERNS.get(genre,DRUM_PATTERNS["Pop"])
    if genre!="Classical":
        pl=4.0;nr=int(total/pl)+1
        for rep in range(nr):
            for dn,off in dp:
                if dn==0:continue
                ht=rep*pl+off
                if ht>=total:break
                dr.addNote(0,9,dn,ht,0.25,min(random.randint(90,115) if style=="Complex" else 100,127))
    stems["drums"]=dr
    # Full mix
    f=MIDIFile(4)
    f.addTrackName(0,0,"Melody");f.addTempo(0,0,tempo);f.addProgramChange(0,0,0,instruments["melody"])
    for n,t,d,v in mp: f.addNote(0,0,n,t,d,v)
    f.addTrackName(1,0,"Chords");f.addTempo(1,0,tempo);f.addProgramChange(1,1,0,instruments["pad"])
    for rep in range(reps):
        for i,ci in enumerate(chords):
            ct=rep*len(chords)*cd+i*cd
            if ct>=total:break
            for iv in ci: f.addNote(1,1,base_note-12+iv,ct,cd,random.randint(45,65))
    f.addTrackName(2,0,"Bass");f.addTempo(2,0,tempo);f.addProgramChange(2,2,0,instruments["bass"])
    for n,t,d,v in mp:
        bn=n-24 if n-24>=24 else n-12
        f.addNote(2,2,bn,t,d,int(v*0.75))
    f.addTrackName(3,0,"Drums");f.addTempo(3,0,tempo)
    if genre!="Classical":
        for rep in range(nr):
            for dn,off in dp:
                if dn==0:continue
                ht=rep*pl+off
                if ht>=total:break
                f.addNote(3,9,dn,ht,0.25,min(random.randint(90,115) if style=="Complex" else 100,127))
    stems["full"]=f
    paths={}
    for sn,mo in stems.items():
        p=f"{base_path}_{sn}.mid"
        with open(p,"wb") as fl: mo.writeFile(fl)
        paths[sn]=p
    return paths

def midi_to_wav(midi_path,wav_path):
    subprocess.run(["fluidsynth","-ni","-F",wav_path,"-r","44100",SOUNDFONT,midi_path],check=True)

def get_scale_notes(mood,key):
    base=KEY_OFFSETS.get(key,0)
    return [NOTE_NAMES[(base+i)%12] for i in MOOD_SCALES.get(mood,MOOD_SCALES["Happy"])]

def get_lyrics(mood,count=8):
    pool=LYRICS_DB.get(mood,LYRICS_DB["Happy"])
    return random.sample(pool,min(count,len(pool)))

# ===== ROUTES =====
@app.get("/",response_class=HTMLResponse)
async def landing(request:Request):
    return templates.TemplateResponse("landing.html",{"request":request})

@app.get("/creator",response_class=HTMLResponse)
async def creator_page(request:Request):
    return templates.TemplateResponse("creator.html",{"request":request})

@app.get("/producer",response_class=HTMLResponse)
async def producer_page(request:Request):
    return templates.TemplateResponse("producer.html",{"request":request})

# Creator: use-case based generation
@app.post("/creator/generate",response_class=HTMLResponse)
async def creator_generate(request:Request, use_case:str=Form(""),prompt:str=Form(""),mood:str=Form(""),genre:str=Form(""),tempo:int=Form(120),style:str=Form("Simple"),duration:int=Form(16)):
    # If use_case provided, use preset
    if use_case and use_case in USE_CASE_PRESETS:
        p=USE_CASE_PRESETS[use_case]
        mood,genre,tempo,style,duration=p["mood"],p["genre"],p["tempo"],p["style"],p["duration"]
    # If prompt provided, parse it
    elif prompt.strip():
        parsed=parse_prompt(prompt)
        mood,genre,tempo,style=parsed["mood"],parsed["genre"],parsed["tempo"],parsed["style"]

    notes_count=max(8,int(duration*tempo/120))
    notes=generate_notes(mood,"C",notes_count)
    ts=datetime.now().strftime("%Y%m%d%H%M%S")
    bn=f"c_{mood}_{genre}_{tempo}_{style}_{ts}"
    bp=os.path.join(OUTPUT_FOLDER,bn)
    sm=generate_stem_midi(notes,bp,tempo,style,genre,mood,"C")
    wp=os.path.join(OUTPUT_FOLDER,f"{bn}_full.wav")
    midi_to_wav(sm["full"],wp)
    return templates.TemplateResponse("creator_result.html",{
        "request":request,"mood":mood,"genre":genre,"tempo":tempo,"style":style,
        "wav_file":f"output/{bn}_full.wav","download_file":f"{bn}_full.wav",
        "use_case":use_case,"prompt":prompt,
    })

# Producer: full control
@app.post("/producer/generate",response_class=HTMLResponse)
async def producer_generate(request:Request,mood:str=Form(...),genre:str=Form(...),tempo:int=Form(...),style:str=Form("Complex"),key:str=Form("C"),duration:int=Form(16),intensity:int=Form(50),prompt:str=Form("")):
    # If prompt provided, use it to override/suggest
    if prompt.strip():
        parsed=parse_prompt(prompt)
        if not mood: mood=parsed["mood"]
        if not genre: genre=parsed["genre"]

    nc=max(8,int(duration*tempo/120))
    if intensity>70: nc=int(nc*1.3)
    elif intensity<30: nc=int(nc*0.7)
    notes=generate_notes(mood,key,nc)
    ts=datetime.now().strftime("%Y%m%d%H%M%S")
    bn=f"p_{mood}_{genre}_{tempo}_{style}_{key}_{ts}"
    bp=os.path.join(OUTPUT_FOLDER,bn)
    sm=generate_stem_midi(notes,bp,tempo,style,genre,mood,key)
    sw={}
    for sn,mp in sm.items():
        wp=os.path.join(OUTPUT_FOLDER,f"{bn}_{sn}.wav")
        midi_to_wav(mp,wp)
        sw[sn]=f"{bn}_{sn}.wav"
    scale_notes=get_scale_notes(mood,key)
    family=FAMILY_CHORDS.get(mood,FAMILY_CHORDS["Happy"])
    lyrics=get_lyrics(mood,8)
    return templates.TemplateResponse("producer_result.html",{
        "request":request,"mood":mood,"genre":genre,"tempo":tempo,"style":style,"key":key,
        "duration":duration,"intensity":intensity,
        "scale_name":MOOD_SCALE_NAMES.get(mood,"Major"),"scale_notes":scale_notes,
        "family_chords":family,"lyrics":lyrics,
        "wav_file":f"output/{sw['full']}","download_file":sw["full"],
        "stems":{k:sw.get(k,"") for k in ["melody","chords","bass","drums","full"]},
        "stem_midis":{k:f"{bn}_{k}.mid" for k in ["melody","chords","bass","drums","full"]},
    })

@app.get("/stream/{filename}")
async def stream_file(filename:str):
    fp=os.path.join(OUTPUT_FOLDER,filename)
    if not os.path.exists(fp): return JSONResponse({"detail":"Not found"},status_code=404)
    return FileResponse(path=fp,media_type='audio/wav')

@app.get("/download/{filename}")
async def download_file(filename:str):
    fp=os.path.join(OUTPUT_FOLDER,filename)
    if not os.path.exists(fp): return JSONResponse({"detail":"Not found"},status_code=404)
    return FileResponse(path=fp,filename=filename,media_type='application/octet-stream')

@app.get("/api/lyrics/{mood}")
async def lyrics_api(mood:str):
    return JSONResponse(content=get_lyrics(mood,8))

@app.get("/api/history")
async def track_history():
    files=[]
    if os.path.exists(OUTPUT_FOLDER):
        for f in sorted(os.listdir(OUTPUT_FOLDER),reverse=True):
            if f.endswith("_full.wav"):
                parts=f.replace("_full.wav","").split("_")
                if len(parts)>=5:
                    files.append({"filename":f,"mode":parts[0],"mood":parts[1],"genre":parts[2],"tempo":parts[3],"url":f"/stream/{f}","download":f"/download/{f}"})
    return JSONResponse(content=files[:10])
