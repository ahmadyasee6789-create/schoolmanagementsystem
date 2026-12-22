"""Render the original Schoolix landing-page tour from existing demo screenshots.

Run from the repository root with backend/venv/Scripts/python.exe.
Requires Pillow, numpy and imageio-ffmpeg. No application or database access.
"""
from pathlib import Path
import math
import subprocess
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import imageio_ffmpeg

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
ASSETS = ROOT / "sms-frontend/public/landing"
W, H, FPS, DURATION = 1920, 1080, 30, 45
WHITE = "#F6F5FF"
MUTED = "#B5B7D0"
PURPLE = "#A58AFF"
TEAL = "#83E2D0"
FONT_DIR = Path("C:/Windows/Fonts")
FONTS = {}

def font(size, bold=False):
    key = (size, bold)
    if key not in FONTS:
        FONTS[key] = ImageFont.truetype(str(FONT_DIR / ("segoeuib.ttf" if bold else "segoeui.ttf")), size)
    return FONTS[key]

def ease(x):
    x = min(1, max(0, x))
    return 1 - (1 - x) ** 3

def text(draw, xy, value, size=28, color=WHITE, bold=False):
    draw.text(xy, value, font=font(size, bold), fill=color, stroke_width=0)

def tracked(draw, xy, value, size=18, color=PURPLE, spacing=4):
    x, y = xy
    for char in value:
        text(draw, (x, y), char, size, color, True)
        x += draw.textlength(char, font=font(size, True)) + spacing

yy, xx = np.mgrid[0:H, 0:W]
base = np.zeros((H, W, 3), dtype=np.float32)
base[:] = [10, 13, 26]
for cx, cy, radius, color in [(1450, 390, 700, [32, 17, 68]), (250, 1000, 680, [6, 23, 29])]:
    glow = np.exp(-((xx-cx)**2+(yy-cy)**2)/(radius**2))
    base += glow[..., None] * np.array(color)
BACKGROUND = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).convert("RGBA")
bd = ImageDraw.Draw(BACKGROUND)
for gx in range(80, W, 120):
    for gy in range(150, 1000, 120):
        bd.ellipse((gx, gy, gx+2, gy+2), fill=(104, 101, 145, 50))

logo = Image.open(ROOT / "sms-frontend/public/logo.png").convert("RGBA")
logo = logo.crop(logo.getbbox())
logo.thumbnail((54, 54), Image.Resampling.LANCZOS)

def wordmark(im, x, y, size=32, icon=True):
    d = ImageDraw.Draw(im)
    if icon:
        im.alpha_composite(logo, (x, y+2))
        x += 66
    text(d, (x, y), "School", size, WHITE, True)
    x += round(d.textlength("School", font=font(size, True)))
    text(d, (x, y), "ix", size, PURPLE, True)

def chrome(im, section, chapter, t):
    d = ImageDraw.Draw(im)
    wordmark(im, 80, 54)
    tracked(d, (1450, 70), "PRODUCT TOUR", 16, MUTED, 3)
    d.line((80, 134, 1840, 134), fill="#303047", width=1)
    text(d, (80, 1008), section, 19, MUTED)
    text(d, (1515, 1008), "DEMO SCHOOL DATA", 15, MUTED)
    text(d, (1800, 1005), f"{chapter:02d}", 22, PURPLE, True)
    d.line((80, 1060, 1840, 1060), fill="#303047", width=2)
    d.line((80, 1060, 80+1760*min(1,t/DURATION), 1060), fill=PURPLE, width=3)

def reveal_layer(im, layer, elapsed, delay=0, dy=30, duration=.8):
    amount = ease((elapsed-delay)/duration)
    if amount <= 0:
        return
    if amount < 1:
        layer = layer.copy()
        layer.putalpha(layer.getchannel("A").point(lambda a: round(a*amount)))
    im.alpha_composite(layer, (0, round(dy*(1-amount))))

def copy_layer(kicker, lines, description, chip=None, x=80, y=260, title_size=72):
    layer = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(layer)
    tracked(d, (x,y), kicker)
    for i,line in enumerate(lines):
        text(d, (x,y+55+i*(title_size+10)), line, title_size, WHITE, True)
    by = y+70+len(lines)*(title_size+10)+25
    for i,line in enumerate(description):
        text(d, (x,by+i*39), line, 27, MUTED)
    if chip:
        cy=by+len(description)*39+40
        cw=round(d.textlength(chip, font=font(21, True)))+44
        d.rounded_rectangle((x,cy,x+cw,cy+49),radius=24,fill="#252039",outline="#59477E",width=1)
        text(d,(x+22,cy+9),chip,21,PURPLE,True)
    return layer

def frame_asset(name, crop=None, width=1100, mobile=False):
    source=Image.open(ASSETS / name).convert("RGB")
    if crop: source=source.crop(crop)
    height=round(source.height*width/source.width)
    source=source.resize((width,height),Image.Resampling.LANCZOS)
    pad=14
    top=20 if mobile else 42
    card=Image.new("RGBA",(width+pad*2,height+top+pad))
    d=ImageDraw.Draw(card)
    d.rounded_rectangle((0,0,card.width-1,card.height-1),radius=30,fill="#171B2C",outline="#67617D",width=2)
    if not mobile:
        for i,c in enumerate(["#A58AFF","#69657F","#69657F"]):
            d.ellipse((20+i*19,17,27+i*19,24),fill=c)
        text(d,(94,9),"Schoolix / Demo Model School",16,MUTED)
    mask=Image.new("L",source.size,0)
    ImageDraw.Draw(mask).rounded_rectangle((0,0,source.width,source.height),radius=12,fill=255)
    card.paste(source,(pad,top),mask)
    return card

FRAMES={
    "dashboard":frame_asset("dashboard.webp",(275,65,1440,900),1100),
    "student":frame_asset("student-profile.webp",(275,65,1440,850),1100),
    "attendance":frame_asset("attendance.webp",(275,65,1440,850),1100),
    "exams":frame_asset("exams-report-cards.webp",(275,65,1440,850),1100),
    "reports":frame_asset("dashboard.webp",(275,205,1440,900),1100),
    "mobile":frame_asset("mobile-dashboard.webp",width=350,mobile=True),
    "intro":frame_asset("dashboard.webp",width=950),
}

def floating(im, asset, x, y, elapsed, duration, scale=.99, amplitude=.025):
    p=ease(elapsed/.95)
    zoom=scale+amplitude*min(1,elapsed/duration)
    size=(round(asset.width*zoom), round(asset.height*zoom))
    resized=asset.resize(size,Image.Resampling.BICUBIC)
    x=round(x+(asset.width-size[0])/2+45*(1-p))
    y=round(y+(asset.height-size[1])/2+24*(1-p)-7*math.sin(elapsed*.65))
    shadow=Image.new("RGBA",(resized.width+80,resized.height+80))
    ImageDraw.Draw(shadow).rounded_rectangle((30,35,resized.width+50,resized.height+55),radius=35,fill=(0,0,0,110))
    shadow=shadow.filter(ImageFilter.GaussianBlur(15))
    if p<1:
        resized.putalpha(resized.getchannel("A").point(lambda a:round(a*p)))
        shadow.putalpha(shadow.getchannel("A").point(lambda a:round(a*p)))
    im.alpha_composite(shadow,(x-40,y-25))
    im.alpha_composite(resized,(x,y))

SCENES=[
    (0,4,"A clearer school day","intro"),
    (4,10,"School dashboard","dashboard"),
    (10,15,"Student management","student"),
    (15,20,"Attendance tracking","attendance"),
    (20,25,"Examinations & grading","exams"),
    (25,30,"Timetables & staff","planning"),
    (30,35,"Reports & analytics","reports"),
    (35,40,"Schoolix on mobile","mobile"),
    (40,45,"Your next school day starts here","outro"),
]
COPY={
    "intro":copy_layer("MEET SCHOOLIX",["School days.","Simplified."],["Your school. Your people.","One connected workspace."],x=80,y=300,title_size=86),
    "dashboard":copy_layer("01 / SCHOOL DASHBOARD",["Your school,","at a glance."],["Students, staff and finances.","A clear view of the day."],"A clearer overview"),
    "student":copy_layer("02 / STUDENT MANAGEMENT",["Every student.","One profile."],["Student details and records,","organized in one place."],"Know your students"),
    "attendance":copy_layer("03 / ATTENDANCE",["Every day.","Accounted for."],["Track attendance.","Review class records."],"See the daily picture"),
    "exams":copy_layer("04 / EXAMS & GRADING",["From marks","to report cards."],["Manage examinations,","grades and student results."],"Make progress visible",title_size=66),
    "reports":copy_layer("06 / REPORTS & ANALYTICS",["See more.","Understand more."],["Explore attendance reports", "and dashboard analytics."],"Clarity for your next decision",title_size=64),
    "mobile":copy_layer("07 / RESPONSIVE DESIGN",["A smaller screen.","The same school."],["The Schoolix dashboard,","adapted for mobile."],"Built for everyday access",x=150,y=300,title_size=76),
}

def feature_card(index, title, subtitle, kind):
    layer=Image.new("RGBA",(W,H))
    d=ImageDraw.Draw(layer)
    x=80+index*595; y=470
    d.rounded_rectangle((x,y,x+565,y+360),radius=28,fill="#1A1B31",outline="#47405F",width=2)
    d.rounded_rectangle((x+32,y+30,x+108,y+106),radius=21,fill="#34234E")
    ix=x+50; iy=y+49
    if kind=="people":
        d.ellipse((ix+9,iy,ix+29,iy+20),outline=PURPLE,width=3)
        d.arc((ix-2,iy+23,ix+40,iy+58),180,360,fill=PURPLE,width=3)
    else:
        d.rounded_rectangle((ix-1,iy,ix+40,iy+40),radius=5,outline=PURPLE,width=3)
        d.line((ix,iy+12,ix+40,iy+12),fill=PURPLE,width=3)
        for a in range(2):
            for b in range(3):
                d.rectangle((ix+7+b*10,iy+20+a*10,ix+10+b*10,iy+23+a*10),fill=PURPLE)
    text(d,(x+32,y+140),title,36,WHITE,True)
    for j,line in enumerate(subtitle): text(d,(x+32,y+207+36*j),line,25,MUTED)
    text(d,(x+32,y+310),f"0{index+1}",19,TEAL,True)
    return layer

CARDS=[feature_card(0,"Class timetables",["Organize recurring lessons", "and weekly schedules."],"calendar"),
       feature_card(1,"Exam timetables",["Bring exam dates and", "schedules into view."],"calendar"),
       feature_card(2,"Staff management",["Manage employee profiles", "and school accounts."],"people")]

def scene_image(index, local, absolute):
    start,end,section,key=SCENES[index]
    duration=end-start
    im=BACKGROUND.copy()
    d=ImageDraw.Draw(im)
    # Slow architectural light arcs, independent of screenshot contents.
    shift=round(10*math.sin(absolute*.35))
    d.arc((1130+shift,-200,2350+shift,1030),75,280,fill="#37304E",width=2)
    d.arc((1190+shift,-140,2290+shift,970),85,260,fill="#28253E",width=1)
    if key in COPY: reveal_layer(im,COPY[key],local,.05)
    if key=="intro":
        floating(im,FRAMES["intro"],890,265,local,duration,1,.025)
    elif key in ("dashboard","student","attendance","exams","reports"):
        floating(im,FRAMES[key],710,177 if key=="dashboard" else 214,local,duration,.965,.025)
    elif key=="planning":
        title=copy_layer("05 / PEOPLE & PLANNING",["Keep the school day connected."],[],x=80,y=220,title_size=67)
        reveal_layer(im,title,local)
        for i,card in enumerate(CARDS): reveal_layer(im,card,local,.25+i*.17,dy=45)
    elif key=="mobile":
        floating(im,FRAMES["mobile"],1250,163,local,duration,.94,.015)
        d=ImageDraw.Draw(im)
        d.line((1040,410,1170,410),fill=PURPLE,width=2)
        d.ellipse((1166,406,1174,414),fill=TEAL)
    elif key=="outro":
        layer=Image.new("RGBA",(W,H)); ld=ImageDraw.Draw(layer)
        wordmark(layer,726,230,68)
        for y,line in [(395,"Bring your school"),(493,"into focus.")]:
            tw=ld.textlength(line,font=font(87,True));text(ld,((W-tw)/2,y),line,87,WHITE,True)
        line="Students. Staff. Attendance. Results."
        tw=ld.textlength(line,font=font(29));text(ld,((W-tw)/2,635),line,29,MUTED)
        ld.rounded_rectangle((785,735,1135,815),radius=40,fill="#6D4BD1",outline="#AC95FF",width=1)
        text(ld,(843,752),"Request a demo",29,WHITE,True)
        reveal_layer(im,layer,local,.1,dy=25)
    chrome(im,section,index+1,absolute)
    return im.convert("RGB")

def frame(t):
    i=next((i for i,(s,e,*_) in enumerate(SCENES) if s<=t<e),len(SCENES)-1)
    start=SCENES[i][0]; local=t-start
    current=scene_image(i,local,t)
    # Dissolve between moving scenes over 0.45 seconds; overall length stays 45s.
    if i and local<.45:
        previous=scene_image(i-1,SCENES[i-1][1]-SCENES[i-1][0]+local,t)
        mix=local/.45;mix=mix*mix*(3-2*mix)
        current=Image.blend(previous,current,mix)
    if t<.4: current=Image.blend(Image.new("RGB",(W,H),"#0A0D1A"),current,ease(t/.4))
    return current

def previews():
    sheet=Image.new("RGB",(1440,810),"#0A0D1A")
    for i,(s,e,*_) in enumerate(SCENES):
        im=frame(s+min(2.5,(e-s)/2))
        im.save(OUT/f"scene-{i+1:02d}.jpg",quality=90)
        im.thumbnail((480,270),Image.Resampling.LANCZOS)
        sheet.paste(im,((i%3)*480,(i//3)*270))
    sheet.save(OUT/"storyboard.jpg",quality=93)
    frame(7).save(OUT/"schoolix-product-tour-poster.webp",quality=88)

def render():
    ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()
    cmd=[ffmpeg,"-y","-f","rawvideo","-vcodec","rawvideo","-s",f"{W}x{H}","-pix_fmt","rgb24","-r",str(FPS),"-i","-","-an","-c:v","libx264","-preset","fast","-crf","21","-pix_fmt","yuv420p","-movflags","+faststart","-metadata","title=Schoolix | A clearer school day","-metadata","comment=Original product tour. Actual demo screenshots; illustrative feature title cards.",str(OUT/"schoolix-product-tour.mp4")]
    with (OUT/"render.log").open("w") as log:
        process=subprocess.Popen(cmd,stdin=subprocess.PIPE,stderr=log)
        try:
            for n in range(FPS*DURATION):
                process.stdin.write(frame(n/FPS).tobytes())
                if n%(FPS*5)==0: print(f"Rendered {n//FPS}/{DURATION} seconds",flush=True)
        finally:
            process.stdin.close()
        if process.wait()!=0: raise RuntimeError("FFmpeg failed; see render.log")
    print(f"Saved {OUT/'schoolix-product-tour.mp4'}",flush=True)

if __name__=="__main__":
    previews()
    if "--preview" not in sys.argv: render()
