"""Assemble the 60 Hz comparison and the 30 Hz court previews into one offline reel."""

import subprocess as sp
import sys

from redwing_timing import CUT_TICKS, LENGTH, PRE_ROLL
from redwing_timing import ROOT as root

folder = root / 'Dist/Redwing-Tempo'
ff = sys.argv[1] if len(sys.argv) > 1 else 'ffmpeg'


def time(n):
    t = max(0, n * 100 // 60 - 1)  # ASS rounds to centiseconds. Switch inside the gap.
    return f'0:00:{t // 100:02d}.{t % 100:02d}'


def show(s, e, x, y, string, size=32, color='ECEEF6', bold=0):
    marks = rf'\an4\pos({x},{y})\fs{size}\c&H{color}&\b{bold}'
    subs.append(f'Dialogue: 0,{time(s)},{time(e)},T,,0,0,0,,{{{marks}}}{string}')


def bar(s, e, x, y, width, height, color):
    marks = rf'\an7\pos({x},{y})\p1\bord0\c&H{color}&'
    subs.append(
        f'Dialogue: 0,{time(s)},{time(e)},T,,0,0,0,,{{{marks}}}m 0 0 l {width} 0 {width} {height} 0 {height}'
    )


subs = [
    """[Script Info]
ScriptType: v4.00+
PlayResX: 1440
PlayResY: 810
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: T,Microsoft YaHei,30,&H00F9F5F3,&H00000000,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,4,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"""
]

sequence = []
sections = [
    ('field', '原速  ·  站定连斩', 1),
    ('run', '原速  ·  前进中连斩', 1),
    ('pair', '原速  ·  俯视对照', 1),
    ('field', '慢放  ·  站定连斩', 3),
    ('run', '慢放  ·  前进中连斩', 3),
    ('pair', '慢放  ·  俯视对照', 4),
]
for mode, label, rate in sections:
    a = len(sequence)
    for step in range(LENGTH):
        i = step if mode == 'pair' else step - step % 2
        sequence.extend([mode + '-' + str(i).zfill(3) + '.jpg'] * rate)
    b = len(sequence)
    bar(a, b, 0, 0, 1440, 67, '251C1B')
    bar(a, b, 0, 750, 1440, 60, '251C1B')
    show(a, b, 34, 34, '赤蝶刀使', 30, 'ABAFFF', 1)
    show(a, b, 194, 34, label, 27, 'FAF8F5', 1)
    show(
        a,
        b,
        1057,
        34,
        '离线回放    /    ' + ('同刻对照' if mode == 'pair' else '默认视距'),
        24,
        'E9DCD8',
    )
    show(
        a,
        b,
        32,
        779,
        (
            '左  原版 13 帧    /    右  新版 16 帧    ·    刀次按右侧显示'
            if mode == 'pair'
            else '俯角 52.5°     /     垂直视场 38°     /     '
            + ('4.6 米每秒' if mode == 'run' else '站定')
        ),
        22,
        'D8D3D0',
    )
    for i, txt in enumerate(['拔刀横斩', '双手斜切', '低位回斩', '举刀下劈']):
        x = 730 + i * 173
        start = a + (PRE_ROLL + CUT_TICKS * i) * rate
        end = start + CUT_TICKS * rate
        for lo, hi, active in ((a, start, 0), (start, end, 1), (end, b, 0)):
            show(lo, hi, x, 779, f'0{i + 1}   ' + txt, 23, 'ABADFF' if active else 'B6ADAE', active)
            if active:
                bar(lo, hi, x, 803, 132, 4, '9DA4FF')
(folder / 'motion.ass').write_text('\n'.join(subs) + '\n', encoding='utf-8-sig')
movie = root / 'Review/Court/Redwing-Tempo.mp4'
command = [
    ff,
    '-y',
    '-v',
    'error',
    '-f',
    'image2pipe',
    '-framerate',
    '60',
    '-c:v',
    'mjpeg',
    '-i',
    'pipe:0',
    '-vf',
    'ass=motion.ass,format=yuv420p',
    '-an',
    '-c:v',
    'libx264',
    '-crf',
    '16',
    '-preset',
    'fast',
    '-threads',
    '8',
    '-movflags',
    '+faststart',
    str(movie),
]
frames = {k: (folder / k).read_bytes() for k in set(sequence)}
with sp.Popen(command, cwd=folder, stdin=sp.PIPE) as proc:
    for f in sequence:
        proc.stdin.write(frames[f])
    proc.stdin.close()
    assert proc.wait() == 0
print(len(sequence), 'frames')
