"""原生 Yblm 扩展地砖图集。每块石板由地形网格绘制，按地形接受阴影。"""
from PIL import Image, ImageEnhance
import numpy as np

TILE_PATH = "TerrainArt/Cityscape/City_BlackMarble.blp"


def paving_atlas(slate):
    # 8×4 扩展地砖。最底层全场只用 Yblm，无其他层需要此图集的透明过渡蒙版。
    size = 128
    stone = slate.convert("RGB")
    w,h = stone.size
    stone = stone.crop((w//5, h//5, w*4//5, h*4//5))
    stone = ImageEnhance.Contrast(stone).enhance(.83).resize((512,512), Image.Resampling.LANCZOS)
    atlas = Image.new("RGB",(8*size,4*size))
    y,x = np.mgrid[:size,:size]
    edge = np.minimum.reduce([x,y,127-x,127-y])
    for k in range(16):
        a,b = k%4*size,k//4*size
        pic = np.asarray(stone.crop((a,b,a+size,b+size)),dtype=float)
        rng = np.random.default_rng(104+k)
        # 一侧受光、一侧暗缝，边缘风化。纹理边界收窄到一至两个纹素。
        light = .89 + .055*np.cos(k*2.7) + .035*np.sin((x+y)/23)
        light += rng.normal(0,.028,x.shape)
        light += np.where((x<3)|(y<3), .24, np.where((x>124)|(y>124),-.21,0))
        light[edge==0] = .54
        pic = np.clip(pic*light[:,:,None]+np.array([0,2,5]),0,255).astype("uint8")
        if k in (8,9):
            pic = np.uint8(pic * [.68,.79,.96] + [0,1,5])
        elif k in (10,11):
            pic = np.uint8(np.minimum(255,pic * [1.24,1.23,1.13] + [4,5,7]))
        elif k>=12:
            # 冰霜、苔痕、余烬和紫晶碎屑，仅出现在各自的外沿地带。
            hue = [(136,191,217),(101,158,91),(226,93,36),(148,95,184)][k-12]
            # 用岩石自身亮部和不同尺度的矿物斑驳，避免同形花纹在边界重复排布。
            specks = np.zeros(x.shape)
            for count, weight in [(9,.08),(26,.09),(65,.08)]:
                noise = Image.fromarray(rng.normal(0,1,(count,count)).astype("float32"))
                specks += weight*np.asarray(noise.resize((size,size),Image.Resampling.BICUBIC))
            mask = np.clip(.12 + specks + (pic[:,:,1].astype(float)-60)/270,0,.52)
            mask *= np.clip(edge/7,.2,1)
            pic = np.uint8(pic*(1-mask[:,:,None])+np.array(hue)*mask[:,:,None])
        tile = Image.fromarray(pic)
        atlas.paste(tile,(a,b))
        atlas.paste(tile,(a+512,b))
    return atlas.resize((512,256),Image.Resampling.LANCZOS)
