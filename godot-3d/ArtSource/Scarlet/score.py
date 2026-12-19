"""Three original, independently looping cues for the moonlit court.
Usage: python score.py path/to/ffmpeg [Gate|NightFlight|Tempest]
Run music.py first only if rebuilding the existing menu and utility sounds.
"""
from pathlib import Path
import sys
from orchestra import Score

OUT = Path(__file__).resolve().parents[2]/'Game/Audio'

# Lead notation uses semitones relative to the tonic, in sixteenth-note units.
# A dash is a rest. Syncopations carry a tied trumpet through the weaker beat.
A = [
    '7:2 12:5 10:1 12:2 15:2 14:1 12:1 10:2',
    '9:4 5:2 7:1 9:1 12:3 10:1 9:2 5:2',
    '3:2 7:2 10:5 8:1 7:2 5:2 3:2',
    '2:6 -:2 3:1 5:1 7:2 11:2 14:2',
    '15:3 14:1 12:4 -:1 7:1 10:2 12:2 15:2',
    '17:3 15:1 14:2 12:2 9:4 12:2 14:2',
    '10:3 8:1 7:4 5:2 3:1 5:1 7:2 10:2',
    '11:6 7:2 5:2 2:2 -:2 7:2'
]
B = [
    '12:6 15:2 19:5 17:1 15:2',
    '14:2 10:4 14:2 17:2 15:1 14:1 10:2 7:2',
    '8:3 10:1 12:2 15:2 14:4 12:2 10:2',
    '9:5 7:1 5:2 12:3 9:1 7:2 5:2',
    '7:2 12:2 15:2 14:1 12:1 19:4 17:2 15:2',
    '17:2 14:3 12:1 10:2 14:2 10:1 8:1 7:2 5:2',
    '3:2 7:2 12:2 14:2 15:3 14:1 12:2 10:2',
    '11:6 14:2 12:4 -:4'
]
C = [
    '-:2 0:1 2:1 3:3 7:1 5:2 3:2 0:2 3:2',
    '5:3 7:1 9:2 12:2 14:2 12:1 9:1 7:4',
    '10:3 8:1 7:2 3:2 5:4 7:2 10:2',
    '11:4 7:2 11:1 12:1 14:6 -:2',
    '12:2 10:2 7:4 5:1 7:1 10:2 12:2 15:2',
    '14:2 12:1 10:1 9:4 -:2 12:2 9:2 5:2',
    '3:2 7:1 8:1 10:3 7:1 5:2 3:2 0:2 3:2',
    '2:4 -:2 -1:2 2:2 5:2 7:1 10:1 11:2'
]
D = [
    '7:2 12:2 10:1 12:1 15:2 19:3 17:1 15:2 14:2',
    '12:3 9:1 5:2 7:2 9:2 12:3 14:1 15:2',
    '14:3 12:1 10:2 7:2 3:2 5:2 7:2 10:2',
    '11:5 7:1 5:2 2:4 -:2 7:2',
    '12:4 7:1 10:1 12:2 15:2 19:4 17:2',
    '15:2 17:3 14:1 12:2 9:3 5:1 7:2 9:2',
    '8:3 10:1 12:4 14:2 15:1 14:1 12:2 8:2',
    '7:6 11:2 12:5 -:3'
]
# Jazz extensions, pedal bass, two major subdominants and chromatic approaches.
chords = {
    'i':(0,0,3,7,14), 'i5':(-5,0,3,7,12),
    'IV':(-7,-3,0,5,7), 'iv':(-7,-4,0,5,8),
    'III':(-9,-2,3,7,10), 'bVI':(-4,0,3,7,8),
    'bVII':(-2,-2,2,5,10), 'V':(-5,-1,2,5,7),
    'ii':(-10,0,2,5,8), 'V7':(-1,-1,2,5,8),
    'N':(-11,-4,1,5,8), 'sus':(-5,0,2,5,7)
}
prog = {
    'A':"i IV III V bVI IV ii V7",
    'B':"bVI bVII i IV bVI bVII ii V",
    'C':"i IV bVI V III IV iv V7",
    'D':"i IV bVII V bVI IV ii V"
}
lead = dict(A=A,B=B,C=C,D=D)
forms = {
    # The first act changes colour under the same four-note pickup. The last
    # two beats of a transition are cut short before a new key answers it.
    'Gate': [('C',62,151),('A',62,154),('C',65,154),('B',62,152)],
    'NightFlight':[('A',66,146),('B',66,149),('C',69,145),('D',67,151),('B',66,149)],
    'Tempest':[('B',68,156),('D',68,158),('C',65,150),('A',69,154),('D',68,158)]
}


def row(sheet):
    start = 0
    for part in sheet.split():
        tone,length = part.split(':')
        if tone!='-':
            yield start*.25, int(tone), int(length)*.25
        start += int(length)
    assert start in (8,16), sheet


def arrange(name):
    gate = name=='Gate'
    final = name=='Tempest'
    bars = [] if gate else [(68 if final else 66,'bell',0,0,152 if final else 138,4)]
    for section,(kind, tonic, speed) in enumerate(forms[name]):
        for j in range(8):
            bpm = speed+(0,1,-1,-2,0,1,0,-3)[j]
            bars.append((tonic,kind,j,section,bpm,4))
        if section in (1,3):
            bars.append((tonic,'turn',0,section,speed-11,2))
    score=Score([(bpm,beats) for _,_,_,_,bpm,beats in bars])
    for i,(root,kind,j,section,bpm,beats) in enumerate(bars):
        def put(instr,offset,onset,sustain,amp,pan=0,cents=0,echo=.18):
            score.note(i,instr,root+offset,onset,sustain,amp,pan,cents,echo)
        def drum(p,onset,volume,pan=0,length=.68):
            score.note(i,-1,p,onset,length,volume,pan,0,.07)
        turn = kind=='turn'
        dream = (kind=='C' and not gate) or (gate and section==0)
        pattern = 'V' if turn or kind=='bell' else prog[kind].split()[j]
        bass,*voice = chords[pattern]
        beat = 60/bpm
        # A contrasting stop before the tutti entrance, with the keyboard
        # picking up the melody from the trumpet rather than doubling it all day.
        if kind=='bell':
            put(14,-12,0,6,.38,.1,0,.62)
            put(14,0,0,4.85,.26,-.19,0,.45)
            for p in (-12,-5,3,12):
                put(19,p,0,3.46,.095,.1,0,.43)
            run=[0,3,7,12,14,15,19,22,24,26,27,31,29,26,23,19]
            if final: run=run[7:]+[14,12,11,7,5,3,2]
            for k,o in enumerate(run):
                put(0,o,k/4,.79,.196,.46-.053*k,0,.41)
                put(6,o-12,k/4+.014,.55,.101,-.43,0,.32)
            for k in range(7):
                drum(38,2.25+k*.25,.056+.04*k,.14)
            drum(36,0,.61)
            continue
        if turn:
            for k,o in enumerate([12,11,7,5,3,2,0,-1]):
                put(6,o+12,k/4,.48,.12,-.27,0,.31)
                put(0,o,k/4,.59,.17,.14)
            put(48,7,0,1.83,.23)
            drum(49,0,.19,-.12,1.8)
            drum(36,0,.39)
            drum(45,1.5,.27)
            drum(47,1.75,.24)
            continue
        if j==0 or j==4:
            drum(49 if j==0 else 57,0,.22 if not dream else .12,-.23,3)
            if j==0 and not gate:
                put(14,0,0,4.8,.117,.19,0,.49)
                put(14,-12,0,3.9,.11,-.14,0,.47)
        for k,v in enumerate(voice[:3]):
            put(48,v,0,4.2,.085 if not final else .101,(-.62,-.09,.53)[k],(-5,0,8)[k],.28)
            if not gate:
                put(19,v-12,0,3.87,.042,-.18,0,.30)
            for at in ([.5,2.5] if dream else [.5,1.5,2.75,3.5]):
                put(45 if gate else 1,v,at,.4,.049,-.36)
        # Moving bass alternates with a syncopated off-beat chord. Last eighth
        # approaches the next root instead of resetting the same ostinato.
        nn = bars[(i+1)%len(bars)]
        nb = chords['V' if nn[1] in ('turn','bell') else prog[nn[1]].split()[nn[2]]][0]+nn[0]-root
        for k,b in enumerate((bass,bass+12,bass+7,bass+12,bass,bass+7,bass+12,nb-1)):
            p=b-24
            if p+root<29: p+=12
            put(33,p,.5*k,.53 if k%2 else .63,.235 if k in (0,3,4) else .166,.03)
        # A two-hand harpsichord figure with turns in the rests. Piano plays
        # across it in contrary motion, leaving the high register to the horn.
        arp=[voice[0],voice[1],voice[2],voice[3],voice[2],voice[1],voice[2],voice[3]+5]
        for k in range(16):
            u = k%8 if j%2==0 else (7-k%8)
            x = arp[u]
            if k%4!=1 or kind in ('D','B'):
                put(6 if not gate else 0,x+(12 if k<8 else 0),k*.25,.49,.108 if k%4==0 else .076,-.39,0,.28)
            if k%2==0:
                put(0,voice[(11-k//2)%4]+(12 if j%4==3 else 0),k*.25,.84,.102,.38,0,.3)
        if j in (1,3,7):
            scale=[0,2,3,5,7,9 if pattern=='IV' else 8,11,12,14,15,17]
            for k,s in enumerate((6,7,6,5,6,4,3,2)):
                put(6,scale[s]+12,3+k*.125,.23,.058,.44,0,.32)
        if not dream and (final or kind=='D'):
            for at in (0,1.75,2.5,3.5):
                put(30,bass-12,at,.46,.067,-.57,-6,.1)
                put(30,bass-5,at,.39,.069,.54,4,.1)
        for t,interval,length in row(lead[kind][j]):
            strong = length>=.7
            offset = interval
            if gate:
                put(0,offset,t,length+.27,.252,.11,0,.35)
                put(73 if section<2 else 40,offset,t+.021,length+.014,.20,-.09,3,.28)
                if section in (1,3):
                    put(56,offset-12,t,length,.142,.02,-3,.27)
                if strong:
                    put(11,offset+12,t,1.58,.086,.28,0,.38)
            elif dream:
                put(40,offset,t,length*1.02,.274,-.04,3,.32)
                put(73,offset+12,t+.022,length,.104,.19,-4,.24)
                put(0,offset,t,length+.31,.213,-.12,0,.35)
            else:
                if strong:
                    # Short grace before a sustained brilliant attack, held much
                    # longer than the surrounding turn. Avoid leading past the loop.
                    if t>.12 or i>0: put(56,offset-2,t-.079,.113,.151,-.15)
                    put(56,offset-12,t,length+.06,.164,.07,-5,.27)
                gain=.38 if strong else .29
                put(56,offset,t,length*(1.025 if strong else .966),gain,-.085,0,.34)
                put(56,offset,t+.022,length*.98,gain*.53,.17,9,.29)
                put(1,offset-12,t,length+.19,.137,-.25,0,.25)
                if final or kind=='B':
                    put(40,offset-12,t+.026,length+.07,.097,.29,-6,.29)
            if length>=1:
                # Violin or flute answers in the space above the held lead.
                counter = voice[1]+12
                put(73 if not gate else 11,counter,t+.45,.58,.06,.43,0,.28)
                put(73,counter+2,t+.93,.55,.049,.43,0,.28)
        if gate and section==0:
            kicks = (0,2,2.75)
        elif kind in ('B','D'):
            kicks = (0,.75,1.5,2,2.5,3.25)
        else:
            kicks = (0,1.5,2,2.75,3.5)
        for at in kicks:
            drum(36,at,.46 if at in (0,2) else .32,0,.93)
        for at in (1,3):
            drum(38,at,.32,-.08,.91)
            drum(40,at+.009,.14,.11,1.06)
        for at in (.75,2.875,3.75):
            drum(38,at,.058,-.16,.34)
        for k in range(8):
            drum(46 if k==7 else 42,k*.5,.093 if k%2==0 else .121,.47,.78)
            if final or (not gate and kind=='B'):
                drum(51,k*.5,.067+(k%2)*.037,-.46,1.5)
                drum(42,k*.5+.25,.062,-.37,.3)
        if j in (3,7):
            for k,p in enumerate((50,47,45,41)):
                drum(p,3+k*.25,.222+.032*k,.44-k*.29,.84)
            drum(38,3.875,.136,.04,.51)
    return score


if __name__=='__main__':
    for name in (sys.argv[2:] or forms.keys()):
        arrange(name).render(sys.argv[1],OUT/(name+'.ogg'))
