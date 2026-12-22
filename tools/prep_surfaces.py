"""Empaca texturas de Poly Haven (CC0). PH=/ruta/ph. color -> webp; normal.xy + rugosidad -> webp"""
import cv2,numpy as np,os
PH=os.environ['PH'];OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'../public/assets/tex')
W='brick_wall_001 brick_wall_006 red_brick_03 plastered_wall blue_plaster_weathered grey_plaster_02 concrete_wall_008 precast_concrete_wall'.split();G='asphalt_02 asphalt_04 concrete_pavement_02 pavement_03 leafy_grass sparse_grass gravel_ground_01 rock_face'.split()
S=1024
for pre,L in(('w',W),('g',G)):
    for i,k in enumerate(L):
        d,n,r=[cv2.resize(cv2.imread(f'{PH}/tex/{k}_{x}.jpg'),(S,S),interpolation=cv2.INTER_AREA) for x in('diff','nor','rough')]
        # quitar variacion muy grande para que no se note la repeticion
        sm=np.tile(cv2.resize(d,(64,64),interpolation=cv2.INTER_AREA).astype(np.float32),(3,3,1));lf=cv2.resize(cv2.GaussianBlur(sm,(0,0),10)[64:128,64:128],(S,S),interpolation=cv2.INTER_CUBIC);d=np.clip(d.astype(np.float32)*(d.reshape(-1,3).mean(0)/np.maximum(lf,8))**.6,0,255).astype(np.uint8)
        cv2.imwrite(f'{OUT}/{pre}{i}_c.webp',d,[cv2.IMWRITE_WEBP_QUALITY,80]);cv2.imwrite(f'{OUT}/{pre}{i}_n.webp',np.dstack([r[...,0],n[...,1],n[...,2]]),[cv2.IMWRITE_WEBP_QUALITY,84]);print(pre,i,k,d.reshape(-1,3).mean(0)[::-1].round())
