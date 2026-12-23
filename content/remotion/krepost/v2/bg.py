import cv2,numpy as np,subprocess,sys
W,H,FPS=1080,1920,60
DUR=7.6
def load(id,t0,t1,speed=1.0):
    c=cv2.VideoCapture(f'{id}.mp4');f=c.get(cv2.CAP_PROP_FPS);c.set(cv2.CAP_PROP_POS_FRAMES,int(t0*f));o=[]
    for _ in range(int((t1-t0)*f)):
        ok,x=c.read()
        if not ok:break
        g=cv2.cvtColor(x,cv2.COLOR_BGR2GRAY).astype(np.float32);g=np.clip((g-18)/(225-18),0,1);o.append((g*255).astype(np.uint8))
    return o,f*speed
def at(cl,t):          # кадр маски чернил, между кадрами — смешение
    o,f=cl;p=np.clip(t*f,0,len(o)-1);i=int(p);j=min(i+1,len(o)-1);a=p-i
    return cv2.addWeighted(o[i],1-a,o[j],a,0) if a>.01 else o[i]
def place(m,cx,cy,w,rot=0): # маска → кадр, 255 = бумага
    s=w/m.shape[1];M=cv2.getRotationMatrix2D((m.shape[1]/2,m.shape[0]/2),rot,s);M[0,2]+=cx-m.shape[1]/2;M[1,2]+=cy-m.shape[0]/2
    return cv2.warpAffine(m,M,(W,H),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT,borderValue=255)
def comp(base,col,m):  # base*m + col*(1-m)
    a=cv2.merge([m]*3);return cv2.add(cv2.multiply(base,a,scale=1/255),cv2.multiply(col,cv2.bitwise_not(a),scale=1/255))
p=cv2.imread('/mnt/user-data/uploads/chka.am/work/krepost/commons/title-1833.jpg')
p=cv2.resize(p,None,fx=1.03,fy=1.03,interpolation=cv2.INTER_CUBIC);x0,y0=150,92
paper=p[y0:y0+H,x0:x0+W].copy();paper=np.clip(paper.astype(np.float32)*np.array([1.06,1.06,1.05])+4,0,255).astype(np.uint8);print(paper.shape)
# чистая бумага для финала: тот же лист без текста (низкие частоты + фактура)
hsv=cv2.cvtColor(paper,cv2.COLOR_BGR2GRAY);ink=cv2.dilate((hsv<cv2.GaussianBlur(hsv,(0,0),25)-16).astype(np.uint8),np.ones((9,9)));clean=cv2.inpaint(cv2.resize(paper,(540,960)),cv2.resize(ink,(540,960)),7,cv2.INPAINT_TELEA);clean=cv2.resize(cv2.GaussianBlur(clean,(0,0),5),(W,H))
rng=np.random.default_rng(1);clean=np.clip(clean.astype(np.float32)+cv2.GaussianBlur(rng.normal(0,9,(H,W,1)).astype(np.float32),(0,0),.8)[...,None],0,255).astype(np.uint8)
h=cv2.imread('/home/claude/chka/content/remotion/krepost/assets/hall.jpg').astype(np.float32)/255
g=h.mean(2);g=np.clip((g-.06)/.80,0,1)**0.92
c0,c1,c2=np.array([16,24,52.]),np.array([84,134,196.]),np.array([232,250,255.])   # BGR: тёплая сепия — тень, золото, свет
gg=g[...,None];h=np.where(gg<.55,c0+(c1-c0)*(gg/.55),c1+(c2-c1)*((gg-.55)/.45));h=np.clip(h,0,255).astype(np.uint8)
hw=1180;hh=int(hw*h.shape[0]/h.shape[1]);h=cv2.resize(h,(hw,hh),interpolation=cv2.INTER_LANCZOS4)
hy=452;hall=clean.copy();pl=h[:,(hw-W)//2:(hw-W)//2+W];fe=np.ones((hh,W,1),np.float32);n=70;ra=np.linspace(0,1,n)[:,None,None];ra=ra*ra*(3-2*ra);fe[:n]*=ra;fe[-n:]*=ra[::-1]
hall[hy:hy+hh]=(hall[hy:hy+hh]*(1-fe)+pl*fe).astype(np.uint8)
RED=np.zeros_like(paper);RED[:]=(118,60,27)
yy=np.linspace(0,1,H)[:,None,None];tx=np.zeros((H,W),np.float32)
for k,a in((6,1),(14,.6),(40,.35)):tx+=a*cv2.resize(np.random.default_rng(k).random((k*2,k)).astype(np.float32),(W,H),interpolation=cv2.INTER_CUBIC)
tx=(tx-tx.min())/(tx.max()-tx.min());RED=np.clip(RED*(1.12-.22*yy)*(.80+.45*tx[...,None]),0,255).astype(np.uint8)
T=dict(m1=.30,cut=2.42,m2=2.62,und=4.50,play=5.58)
z=1.42;q=cv2.resize(p,None,fx=z,fy=z,interpolation=cv2.INTER_CUBIC);X,Y=int(560*z-500),int(560*z-690);paper2=np.clip(q[Y:Y+H,X:X+W].astype(np.float32)*1.06+4,0,255).astype(np.uint8);print(paper2.shape)
A=load(470,.45,6,1.5);B=load(489,.45,6,1.25);C=load(469,1.7,8,2.0);D=load(505,.2,6,3.2)
def inkB(tb): return cv2.min(place(at(B,tb),540,760,1960,90),place(at(A2,tb),540,770,1960,-90))
A2=([cv2.flip(x,0) for x in A[0]],A[1])
def frame(t):
    full=np.full((H,W),255,np.uint8)
    if t<T['cut']:
        m=place(at(A,t-T['m1']),540,760,1960,90) if t>T['m1'] else full
        return comp(paper,RED,m)
    if t<T['und']: m=inkB(t-T['m2']) if t>T['m2'] else full
    else:
        k=min(1,(t-T['und'])/.6);k=k*k*(3-2*k);tb=(T['und']-T['m2'])*(1-k)**1.7;m=inkB(tb) if tb>.02 else full
    out=comp(paper2,RED,m)
    if t>=T['play']:
        u=t-T['play'];m=cv2.min(place(at(D,u),540,900,2300),place(at(C,u),540,860,2500,90));fill=max(0,(u-.28)/.42)
        if fill>0:m=np.clip(m.astype(np.float32)*(1-min(1,fill)),0,255).astype(np.uint8)
        out=comp(out,hall,m)
    return out
if __name__=='__main__':
    P=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-c:v','libx264','-crf','12','-preset','fast','-pix_fmt','yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','bg.mp4'],stdin=subprocess.PIPE)
    for i in range(int(DUR*FPS)):P.stdin.write(frame(i/FPS).tobytes())
    P.stdin.close();P.wait()
