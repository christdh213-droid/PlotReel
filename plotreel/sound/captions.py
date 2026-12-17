"""Captions burned into the video: one readable phrase at a time, the key word in colour (ASS format)."""
import re

HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Story,{font},98,&H00FFFFFF,&H00FFFFFF,&H00080706,&H00080706,0,0,0,0,100,100,0,0,1,7,0,5,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
WEAK = {'to', 'a', 'an', 'the', 'at', 'of', 'in', 'my', 'your', 'and', 'his', 'her', 'it', 'is', 'was'}


def stamp(t):
    s, c = divmod(round(t * 100), 100)
    return f'{s // 3600}:{s // 60 % 60:02}:{s % 60:02}.{c:02}'


def phrases(words):
    """One readable phrase per beat, favouring complete clauses over single words."""
    n=len(words)
    cost=[float('inf')]*n+[0]
    next_word=[n]*n
    for i in reversed(range(n)):
        a=words[i][0]
        for j in range(i,min(i+4,n)):
            if j>i and (words[j][0]-words[j-1][1]>.205 or
                        words[j-1][2].endswith(('.','?','!',','))):
                break
            b=words[j][1]
            text=' '.join(w[2] for w in words[i:j+1])
            if j>i and (len(text)>18 or b-a>1.2):
                break
            penalty=(b-a-.82)**2+.17+.29*(j==i)+.7*(b-a<.18)
            if words[j][2].casefold() in WEAK:
                penalty+=.32
            if cost[j+1]+penalty<cost[i]:
                cost[i]=cost[j+1]+penalty
                next_word[i]=j+1
    rows=[]
    i=0
    while i<n:
        j=next_word[i]
        rows.append([words[i][0],words[j-1][1],' '.join(w[2] for w in words[i:j])])
        i=j
    return rows


def write(timeline, fps, path, look):
    """look: {"font", "y" (of 1920), "color", "size"}."""
    lines = [HEADER.replace('{font}', look['font'])]
    c = look['color']
    key = f'{{\\1c&H{c[4:6]}{c[2:4]}{c[0:2]}&}}'
    for item in timeline:
        end = (item['offset'] + item['count']) / fps
        rows = phrases(item['words'])
        for i, (a, b, text) in enumerate(rows):
            parts = re.sub(r'[{}\\]', '', text).strip(',').split()
            if not parts:
                continue
            head, focus = ' '.join(parts[:-1]), parts[-1].upper()
            size = min(look['size'], round(1370 / max(len(head), len(focus), 1)))
            stop = min(end, rows[i + 1][0] if i + 1 < len(rows) else end, b + .174)
            lines.append(f'Dialogue: 1,{stamp(a)},{stamp(stop)},Story,,0,0,0,,{{\\pos(540,{look["y"]})\\fs{size}}}{head + chr(92) + "N" if head else ""}{key}{focus}\n')
    path.write_text(''.join(lines), 'utf8')
