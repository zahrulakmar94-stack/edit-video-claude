import subprocess
from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageFilter
W,H=1920,1080
WD="/home/claude/work"
FD="/usr/share/fonts/opentype/inter/"
SYM="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
def F(s,w="Regular"): return ImageFont.truetype(FD+f"Inter-{w}.otf",s)
BG=(246,245,242); INK=(17,17,20); GRAY=(110,110,118); LINE=(220,218,213)
RED=(229,72,77); GREEN=(48,164,108); BLUE=(62,99,221); AMBER=(232,155,20)
def tint(c,a=0.12): return tuple(int(255*(1-a)+v*a) for v in c)

def wrap(d,text,f,maxw):
    lines=[];cur=""
    for w in text.split():
        t=(cur+" "+w).strip()
        if d.textlength(t,font=f)<=maxw: cur=t
        else: lines.append(cur);cur=w
    if cur: lines.append(cur)
    return lines

def pill(d,x,y,color,label,sym=None):
    f=F(28,"Bold"); tw=d.textlength(label,font=f)
    pad=26; sw=44 if sym else 0
    w=int(tw+pad*2+sw); h=62
    d.rounded_rectangle((x,y,x+w,y+h),radius=31,fill=tint(color,0.14))
    cx=x+pad
    if sym:
        d.ellipse((cx,y+13,cx+36,y+49),fill=color)
        d.text((cx+18,y+31),sym,font=ImageFont.truetype(SYM,22),fill="white",anchor="mm")
        cx+=sw
    d.text((cx,y+32),label,font=f,fill=color,anchor="lm")
    return h

def block(d,x,y,w,color,label,sym,body):
    ph=pill(d,x,y,color,label,sym)
    f=F(36); yy=y+ph+22
    for ln in wrap(d,body,f,w):
        d.text((x,yy),ln,font=f,fill=INK); yy+=50
    return yy

def shadow(im,box,r=28,blur=26,off=12,alpha=60):
    sh=Image.new("RGBA",im.size,(0,0,0,0)); d=ImageDraw.Draw(sh)
    x0,y0,x1,y1=box
    d.rounded_rectangle((x0,y0+off,x1,y1+off),radius=r,fill=(0,0,0,alpha))
    sh=sh.filter(ImageFilter.GaussianBlur(blur))
    im.paste(sh,(0,0),sh)

def freeze(name,idx,total,title,box,bc,A,B,why):
    src=Image.open(f"{WD}/fr/f_{name}.png").convert("RGB")
    im=Image.new("RGB",(W,H),BG).convert("RGBA"); d=ImageDraw.Draw(im)
    # header
    d.text((90,92),f"{idx:02d} / {total:02d}",font=F(26,"SemiBold"),fill=GRAY,anchor="lm")
    d.text((90,150),title,font=F(62,"Bold"),fill=INK,anchor="lm")
    # frame
    fw,fh=1060,596; fx,fy=90,214
    small=src.resize((fw,fh),Image.LANCZOS)
    if box:
        s=fw/W; b=[int(v*s) for v in box]
        dim=ImageEnhance.Brightness(small).enhance(0.38)
        dim.paste(small.crop(tuple(b)),(b[0],b[1])); small=dim
    shadow(im,(fx,fy,fx+fw,fy+fh))
    mask=Image.new("L",(fw,fh),0); ImageDraw.Draw(mask).rounded_rectangle((0,0,fw,fh),radius=28,fill=255)
    im.paste(small,(fx,fy),mask)
    d=ImageDraw.Draw(im)
    if box:
        s=fw/W
        b=[fx+int(box[0]*s)-6,fy+int(box[1]*s)-6,fx+int(box[2]*s)+6,fy+int(box[3]*s)+6]
        d.rounded_rectangle(b,radius=16,outline=bc,width=7)
    # right column
    x=1260; w=570
    y=block(d,x,214,w,A[0],A[1],A[2],A[3])
    ly=max(y+34,520)
    d.line((x,ly,x+w,ly),fill=LINE,width=2)
    block(d,x,ly+34,w,B[0],B[1],B[2],B[3])
    # why
    d.line((90,858,90,990),fill=AMBER,width=6)
    d.text((124,874),"KENAPA",font=F(24,"Bold"),fill=AMBER,anchor="lm")
    f=F(33); yy=900
    for ln in wrap(d,why,f,1030): d.text((124,yy),ln,font=f,fill=(60,60,68)); yy+=46
    # progress dots
    for i in range(total):
        cx=1260+i*34; cy=1000
        d.ellipse((cx,cy,cx+16,cy+16),fill=INK if i+1==idx else LINE)
    im.convert("RGB").save(f"{WD}/seg/card_{name}.png")

def banner(i,tag,color,text):
    im=Image.new("RGBA",(W,H),(0,0,0,0))
    tf=F(30,"Bold"); xf=F(40,"SemiBold")
    d0=ImageDraw.Draw(im)
    tw=d0.textlength(tag,font=tf); xw=d0.textlength(text,font=xf)
    w=int(34+30+tw+28+xw+44); h=96; x=70; y=H-70-h
    sh=Image.new("RGBA",im.size,(0,0,0,0))
    ImageDraw.Draw(sh).rounded_rectangle((x,y+8,x+w,y+h+8),radius=48,fill=(0,0,0,90))
    sh=sh.filter(ImageFilter.GaussianBlur(16)); im.alpha_composite(sh)
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((x,y,x+w,y+h),radius=48,fill=(255,255,255,238))
    cx=x+34; d.ellipse((cx,y+h/2-11,cx+22,y+h/2+11),fill=color+(255,))
    d.text((cx+22+18,y+h/2),tag,font=tf,fill=color+(255,),anchor="lm")
    d.text((cx+22+18+tw+26,y+h/2),text,font=xf,fill=INK+(255,),anchor="lm")
    im.save(f"{WD}/seg/ban_{i}.png")

def endcard():
    im=Image.new("RGB",(W,H),BG); d=ImageDraw.Draw(im)
    d.text((150,150),"Ringkasan",font=F(30,"SemiBold"),fill=GRAY,anchor="lm")
    d.text((150,230),"Untuk pekerja baharu",font=F(84,"Bold"),fill=INK,anchor="lm")
    items=[("Henti dan kunci mesin sebelum tangan masuk",RED),("Jangan tiup chip guna air gun",RED),("Kenal lokasi butang E-STOP",BLUE),("Pakai cermin mata, pelindung telinga, kasut keselamatan",BLUE),("Pegang komponen tajam dengan sarung tangan tahan potong",GREEN)]
    y=360
    for i,(t,c) in enumerate(items,1):
        d.text((150,y+40),f"{i:02d}",font=F(54,"Bold"),fill=c,anchor="lm")
        d.text((290,y+40),t,font=F(44,"Medium"),fill=INK,anchor="lm")
        d.line((150,y+98,1770,y+98),fill=LINE,width=2)
        y+=120
    im.save(f"{WD}/seg/card_end.png")

def run(c): subprocess.run(c,check=True)
def enc(): return ["-c:v","libx264","-preset","veryfast","-crf","21","-pix_fmt","yuv420p","-r","30","-c:a","aac","-b:a","128k","-ar","48000","-ac","2"]

plan=[
 (0,1.5,("PERHATI",AMBER,"Bersihkan chip guna air gun"),
  dict(name="a",title="Tiup chip guna air gun",box=(380,320,700,800),bc=RED,
   A=(RED,"SALAH","✗","Tiup chip guna air gun. Serpihan logam terpelanting ke mata, muka dan orang sekeliling."),
   B=(GREEN,"BETUL","✓","Henti mesin dahulu. Guna berus atau pengait chip. Kalau terpaksa guna air gun, wajib cermin mata keselamatan dan jangan halakan ke orang."),
   why="Serpihan kecil bergerak laju dan tajam. Satu yang kena mata boleh cedera serius. Pekerja lain di sekitar juga terdedah.",dur=6)),
 (1.5,5.5,("BAHAYA",RED,"Tangan masuk dekat chuck"),
  dict(name="b",title="Tangan dan sarung tangan dekat chuck",box=(660,480,1300,940),bc=RED,
   A=(RED,"SALAH","✗","Tangan bersarung masuk dekat chuck dan turret. Kain sarung tangan boleh tersangkut pada bahagian berputar."),
   B=(GREEN,"BETUL","✓","Pastikan spindle berhenti sepenuhnya, kunci mesin (LOTO) dan pastikan ia tak boleh start sendiri. Baru tangan masuk."),
   why="Dalam video tak nampak mesin dikunci. Anggap mesin boleh bergerak sehingga disahkan berhenti dan dikunci.",dur=6)),
 (5.5,8,("PERHATI",AMBER,"Panel kawalan mesin"),
  dict(name="c",title="Butang E-STOP",box=(770,15,960,175),bc=AMBER,
   A=(BLUE,"KENAL",None,"Butang merah besar di panel kawalan. Tahu lokasinya sebelum mula kerja."),
   B=(GREEN,"TEKAN BILA","✓","Tangan atau baju tersangkut, benda jatuh dalam mesin, atau ada orang dalam bahaya. Tekan terus, jangan tunggu."),
   why="E-Stop hentikan mesin serta-merta. Jangan letak apa-apa di depan panel dan jangan tutup butang ni.",dur=5.5)),
 (8,13,("INGAT",BLUE,"Kawasan kerja basah dan berminyak"),
  dict(name="d",title="PPE dan lantai licin",box=None,bc=AMBER,
   A=(BLUE,"WAJIB PAKAI",None,"Cermin mata keselamatan, pelindung telinga dan kasut keselamatan sepanjang di kawasan mesin."),
   B=(AMBER,"LANTAI LICIN","!","Lantai basah dan berminyak. Jalan perlahan dan lapor tumpahan terus."),
   why="Minyak dan chip di lantai boleh buat tergelincir. Bunyi mesin yang kuat dalam jangka panjang boleh merosakkan pendengaran.",dur=6)),
 (13,17.5,("SELAMAT",GREEN,"Periksa komponen siap"),
  dict(name="e",title="Pegang komponen dan bakul",box=(560,500,1320,800),bc=GREEN,
   A=(GREEN,"BETUL","✓","Sarung tangan dipakai bila pegang komponen. Pastikan jenis tahan potong."),
   B=(BLUE,"INGAT",None,"Tepi komponen tajam dan ada burr. Jangan penuhkan bakul, angkat dengan lutut bengkok dan belakang lurus."),
   why="Burr dan tepi tajam punca biasa tangan luka. Bakul yang penuh dan berat boleh cederakan belakang.",dur=5.5)),
 (17.5,21.6,("INGAT",BLUE,"Berhenti, kunci, pakai PPE"),None),
]
endcard()
total=sum(1 for p in plan if p[3])
files=[]; k=0; XF=0.45
for i,(s,e,bn,fz) in enumerate(plan):
    banner(i,*bn)
    out=f"{WD}/seg/p{i}.mp4"
    run(["ffmpeg","-v","error","-y","-ss",str(s),"-t",str(e-s),"-i",f"{WD}/vid.mov","-i",f"{WD}/seg/ban_{i}.png",
         "-filter_complex","[0:v]fps=30,scale=1920:1080,format=yuva420p[a];[a][1:v]overlay=0:0,format=yuv420p[v]",
         "-map","[v]","-map","0:a:0"]+enc()+[out]); files.append(out)
    if fz:
        k+=1
        fr=f"{WD}/fr/f_{fz['name']}.png"
        run(["ffmpeg","-v","error","-y","-ss",str(e),"-i",f"{WD}/vid.mov","-frames:v","1",fr])
        freeze(fz["name"],k,total,fz["title"],fz["box"],fz["bc"],fz["A"],fz["B"],fz["why"])
        fo=f"{WD}/seg/z_{fz['name']}.mp4"; d=fz["dur"]
        L=lambda t,p:["-loop","1","-framerate","30","-t",str(t),"-i",p]
        run(["ffmpeg","-v","error","-y"]+L(XF,fr)+L(d,f"{WD}/seg/card_{fz['name']}.png")+L(XF,fr)+
             ["-f","lavfi","-t",str(d),"-i","anullsrc=r=48000:cl=stereo",
              "-filter_complex",f"[0:v]scale=1920:1080,format=yuv420p[a];[1:v]scale=1920:1080,format=yuv420p[b];[2:v]scale=1920:1080,format=yuv420p[c];[a][b]xfade=transition=fade:duration={XF}:offset=0[x];[x][c]xfade=transition=fade:duration={XF}:offset={d-XF}[v]",
              "-map","[v]","-map","3:a"]+enc()+[fo]); files.append(fo)
fo=f"{WD}/seg/z_end.mp4"
run(["ffmpeg","-v","error","-y","-loop","1","-framerate","30","-t","6","-i",f"{WD}/seg/card_end.png",
     "-f","lavfi","-t","6","-i","anullsrc=r=48000:cl=stereo","-map","0:v","-map","1:a"]+enc()+[fo]); files.append(fo)
open(f"{WD}/seg/list.txt","w").write("".join(f"file '{f}'\n" for f in files))
run(["ffmpeg","-v","error","-y","-f","concat","-safe","0","-i",f"{WD}/seg/list.txt","-c","copy","-movflags","+faststart",f"{WD}/IMG_8250_moden.mp4"])
print("done")
