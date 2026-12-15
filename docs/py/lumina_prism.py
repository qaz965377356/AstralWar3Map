"""H009 Q. The first frame marks the real hit; travelling crystal is an afterimage."""
from math import cos, pi, sin, tau
from pathlib import Path
import argparse
import mdx800_codec as codec
from astral_crown import Crown, NIGHT, CYAN, ICE, WHITE, VIOLET, GOLD, strips, flare, rays, ring


def ray(link):
    length = 400 if link else 640
    end = 420 if link else 610
    m = Crown('LuminaLink' if link else 'LuminaPrism', length+86, end)
    m.data['tex_anims'] = [[(0,0,0,0),(end,-3,0,0)]]
    w = .60 if link else 1
    def filaments(width, offset=0, turns=0, phase=0, uv='soft'):
        def edge(i,t,k):
            a = phase + i*pi/2 + turns*tau*t
            f = sin(pi*t)**.62
            r = w*(offset*f + k*width*(.24+.76*f))
            return length*t, r*cos(a), r*sin(a)
        return strips(2 if offset else 3,32,edge,uv)
    sustain = [(0,.96),(95,.96),(end-186,.55)]
    m.layer(filaments(41),NIGHT,[(0,1),(140,.94),(end-150,.42)],dark=True)
    m.layer(filaments(16),GOLD if link else CYAN,sustain)
    m.layer(filaments(8),ICE,sustain)
    m.layer(filaments(23),WHITE,[(0,.83),(75,.83),(137,0)])
    m.layer(filaments(55),VIOLET if link else CYAN,[(0,.48),(75,.48),(224,0)])
    for phase,tint in [(0,GOLD),(pi,VIOLET if not link else ICE)]:
        m.layer(filaments(12,25,.48,phase,'flow'),tint,sustain,flow=True)
    if not link:
        # Six facets travel forward on the same crystal, with no opaque return stroke.
        travel = m.bone('Refraction',trn=[(0,0,0,0),(107,176,0,0),(240,432,0,0),(310,502,0,0)])
        def facets(i,t,k):
            a = i*pi/3
            r = (30+k*7)*min(1,t/.26,(1-t)/.74)
            return 138*t,r*cos(a),r*sin(a)
        m.layer(strips(6,12,facets,'solid'),GOLD,[(0,0),(55,.91),(248,.79),(310,0)],travel)
        m.layer(strips(1,1,lambda i,t,k:(46,(2*t-1)*91,91*k),'star'),CYAN,
                [(0,0),(40,.91),(218,.77),(310,0)],travel,star=True)
        m.layer(strips(1,1,lambda i,t,k:(12,(2*t-1)*81,81*k),'star'),GOLD,
                [(0,1),(91,1),(310,0)],star=True)
        m.sparks('Launch',1,12,287,.29,12,at=6,color=CYAN)
    return m.spec(126)


def lane():
    m = Crown('LuminaLane',662,520)
    # 600 x ±100 is the shared pathFx basis. The two decorated rails mark ±135 in game.
    def rail(i,t,k):
        side = 1 if i else -1
        return 600*t,side*(93+7*k)*min(1,.88+1.7*t),18
    m.layer(strips(2,20,rail),NIGHT,[(0,.81),(95,.7),(390,0)],dark=True)
    m.layer(strips(2,20,rail),CYAN,[(0,.75),(95,.68),(282,.32)])
    def mark(i,t,k):
        side = 1 if i%2 else -1
        return 54+146*(i//2)+74*t,side*(90+10*k*sin(pi*t)),19
    m.layer(strips(8,8,mark),GOLD,[(0,.82),(90,.88),(400,0)])
    def sigil(i,t,k):
        side = 1 if i%2 else -1
        return 52+146*(i//2)+80*t,side*(93-24*(1-abs(2*t-1))+6*k*sin(pi*t)),21
    m.layer(strips(8,8,sigil),GOLD,[(0,.86),(116,.77),(327,0)])
    return m.spec(83)


def contact():
    m = Crown('LuminaSpark',132,390)
    expand = m.bone('Bloom',scl=[(0,.42),(75,.87),(190,1.12),(390,1.20)])
    m.layer(flare(96,0),NIGHT,[(0,.92),(105,.81)],dark=True,star=True)
    m.layer(rays(8,0,78,12,3,25),GOLD,[(0,.95),(82,.95),(243,0)],expand)
    m.layer(ring(45,10,2,4,.24),CYAN,[(0,.84),(106,.95)],expand)
    m.layer(flare(91,4),ICE,[(0,1),(75,1),(230,0)],star=True)
    m.sparks('Scatter',4,7,245,.28,12,at=12,tail=True,color=ICE)
    return m.spec(85)


def specs():
    return [ray(False),ray(True),lane(),contact()]


def export(root):
    for rel,spec,_ in specs():
        dest = root/rel
        dest.parent.mkdir(parents=True,exist_ok=True)
        data = codec.compile_model(spec)[1]
        assert codec.parse_mdx_binary(data)['format_version']==800
        dest.write_bytes(data)
        print(dest.name,len(data))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--resource',type=Path,default=Path(__file__).resolve().parents[2]/'map/resource')
    export(parser.parse_args().resource)
