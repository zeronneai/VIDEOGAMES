"""Prepara texturas de personaje a partir de los assets CC0 de MakeHuman. SYS=/ruta/sys python3 tools/prep_textures.py"""
import cv2,numpy as np,os
S=os.environ['SYS'];OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'../public/assets/tex');os.makedirs(OUT,exist_ok=True)
rd=lambda f:cv2.imread(f'{S}/{f}',cv2.IMREAD_UNCHANGED)
def wr(n,i,s,q=86):cv2.imwrite(f'{OUT}/{n}.webp',cv2.resize(i,(s,s),interpolation=cv2.INTER_AREA),[cv2.IMWRITE_WEBP_QUALITY,q])
# --- pieles: solo se conserva lo que se ve (cabeza, cuello, brazos, manos, rodillas) ---
for k,f in dict(claro='young_caucasian_male2/young_lightskinned_male_diffuse2.png',asia='young_asian_male/young_lightskinned_male_diffuse3.png',oscuro='young_african_male/young_darkskinned_male_diffuse.png',mujer='young_caucasian_female/young_lightskinned_female_diffuse.png').items():
    i=rd('skins/'+f)
    if i is None:
        import glob;i=cv2.imread(glob.glob(f"{S}/skins/{f.split('/')[0]}/*.png")[0])
    i=i[...,:3];h,w=i.shape[:2];Y,X=np.mgrid[0:h,0:w].astype(np.float32);u=X/w;v=Y/h
    m=((u>.12)&(u<.62)&(v>.20)&(v<.71)&(np.abs(u-.38)<.21)).astype(np.float32);m=cv2.GaussianBlur(m,(0,0),w*.012);med=np.median(i[int(h*.25):int(h*.45),int(w*.3):int(w*.46)].reshape(-1,3),0)
    i=(i*(1-m[...,None])+med*m[...,None]).astype(np.uint8);print(k,w,med);wr('skin_'+k,i,2048,84)
# --- ropa: sin logotipos ---
def inp(i,boxes):
    m=np.zeros(i.shape[:2],np.uint8);h,w=m.shape
    for a,b,c,d in boxes:m[int(b*h):int(d*h),int(a*w):int(c*w)]=255
    s=cv2.resize(i,(512,512),interpolation=cv2.INTER_AREA);o=cv2.inpaint(s,cv2.resize(m,(512,512),interpolation=0),5,cv2.INPAINT_TELEA);o=cv2.resize(o,(w,h),interpolation=cv2.INTER_CUBIC);k=cv2.GaussianBlur(m,(0,0),4)[...,None]/255.;return (i*(1-k)+o*k).astype(np.uint8)
for n,f,b in(('tee','male_casualsuit06',[(.12,.08,.62,.26)]),('jacket','male_casualsuit05',[(.84,0,1,.04)]),('fem','female_casualsuit01',[(.74,.17,.90,.42)])):
    d=rd(f'clothes/{f}/{f}_diffuse.png')[...,:3];d=inp(d,b);h=d.shape[0]
    if n=='tee':d[:int(.445*h)]=205
    if n=='fem':d[:int(.445*h)]=205;d[int(.56*h):int(.92*h),int(.72*h):]=205
    a=rd(f'clothes/{f}/{f}_ao.png')
    if a is not None:
        a=a[...,0] if a.ndim==3 else a;a=cv2.resize(a,d.shape[1::-1]).astype(np.float32)/255;d=np.clip(d*(.35+.65*a)[...,None],0,255).astype(np.uint8)
    wr('suit_'+n,d,1024);N=rd(f'clothes/{f}/{f}_normal.png')
    if N is None:N=np.full((8,8,3),(255,128,128),np.uint8)
    wr('suit_'+n+'_n',N[...,:3],1024,88);print(n,d.shape,N.shape)
wr('shoe',rd('clothes/shoes06/shoes06_diffuse.png')[...,:3],1024);wr('eye',rd('eyes/materials/brown_eye.png')[...,:3],512,90)
b=cv2.resize(rd('eyebrows/eyebrow012/eyebrow012.png'),(512,512));l=cv2.resize(rd('eyelashes/eyelashes02/eyelashes02.png'),(512,512));print(b.shape,l.shape);wr('brow',np.hstack([b,l]).astype(np.uint8),1024) if 0 else cv2.imwrite(OUT+'/brow.webp',np.hstack([b,l]),[cv2.IMWRITE_WEBP_QUALITY,88])
import glob
for k,f in dict(short='short01',quiff='short02',side='short04',afro='afro01',tail='ponytail01',bob='bob01').items():
    i=cv2.imread(glob.glob(f'{S}/hair/{f}/*_diffuse.png')[0],cv2.IMREAD_UNCHANGED);i=i[:,:,:4];i=cv2.resize(i,(1024,1024),interpolation=cv2.INTER_AREA);a=i[...,3];g=i[...,:3].astype(np.float32).mean(2);mu=g[a>128].mean();L=np.clip(g/mu*105,0,255)
    # rellenar bordes transparentes para que no salga halo
    M=(a>40).astype(np.float32);bl=cv2.GaussianBlur(L*M,(0,0),6)/np.maximum(cv2.GaussianBlur(M,(0,0),6),1e-3);L=np.where(a>40,L,bl);cv2.imwrite(f'{OUT}/hair_{k}.webp',np.dstack([L,L,L,a]).astype(np.uint8),[cv2.IMWRITE_WEBP_QUALITY,85])
