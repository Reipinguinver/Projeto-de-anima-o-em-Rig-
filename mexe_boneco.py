"""Mexe-Boneco: editor de animação 2D com bonecos articulados (PySide6)."""
import sys, os, json, math, base64, copy, time, subprocess
from PySide6.QtCore import Qt, QPointF, QRectF, QTimer, QSize
from PySide6.QtGui import (QPainter, QColor, QPen, QPolygonF, QPainterPath, QImage, QFont, QAction, QPalette, QFontMetrics, QTransform, QLinearGradient, QBrush, QPixmap, QIcon)
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QPushButton, QSlider,
    QLabel, QCheckBox, QComboBox, QSpinBox, QColorDialog, QFileDialog, QDialog, QLineEdit, QListWidget,
    QScrollArea, QGridLayout, QMessageBox, QSizePolicy, QFrame, QFormLayout, QDoubleSpinBox, QMenu, QInputDialog, QSplitter, QToolButton)

VERSION = "2.3"
PI = math.pi
INK = '#14213d'
rd = math.degrees
RH = QPainter.RenderHint
PEN = (Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)

SK = {
    'boneco': [('torso', 'r', 70, PI), ('head', 'torso', 22, 0), ('la1', 'torso', 45, PI - .4), ('la2', 'la1', 40, .1),
               ('ra1', 'torso', 45, PI + .4), ('ra2', 'ra1', 40, -.1), ('ll1', 'r', 50, .15), ('ll2', 'll1', 50, -.05),
               ('rl1', 'r', 50, -.15), ('rl2', 'rl1', 50, .05)],
    'gato': [('body', 'r', 60, PI / 2), ('neck', 'body', 22, .83), ('head', 'neck', 10, -.7), ('t1', 'r', 28, -2.2),
             ('t2', 't1', 26, -.5), ('fl1', 'body', 26, -1.47), ('fl2', 'fl1', 24, .1), ('fr1', 'body', 26, -1.3),
             ('fr2', 'fr1', 24, .1), ('hl1', 'r', 26, .2), ('hl2', 'hl1', 24, -.3), ('hr1', 'r', 26, -.05),
             ('hr2', 'hr1', 24, -.2)],
}
PROPS = {'bola': ('Bola', '⚽', 22), 'caixa': ('Caixa', '📦', 24), 'arvore': ('Árvore', '🌳', 50),
         'casa': ('Casa', '🏠', 50), 'sol': ('Sol', '☀️', 0), 'nuvem': ('Nuvem', '☁️', 0),
         'estrela': ('Estrela', '⭐', 0), 'coracao': ('Coração', '❤️', 0), 'balao': ('Balão de fala', '💬', 0)}
PROP_Y = {'bola': 328, 'caixa': 326, 'arvore': 300, 'casa': 300, 'sol': 60, 'nuvem': 70, 'estrela': 120,
          'coracao': 120, 'balao': 80}
BK = {'arvore', 'casa', 'sol', 'nuvem'}
LB = {'torso': 'Tronco', 'head': 'Cabeça', 'la1': 'Braço E', 'la2': 'Antebraço E', 'ra1': 'Braço D',
      'ra2': 'Antebraço D', 'll1': 'Coxa E', 'll2': 'Perna E', 'rl1': 'Coxa D', 'rl2': 'Perna D', 'body': 'Corpo',
      'neck': 'Pescoço', 't1': 'Rabo 1', 't2': 'Rabo 2', 'fl1': 'Pata diant. E', 'fl2': 'Pé diant. E',
      'fr1': 'Pata diant. D', 'fr2': 'Pé diant. D', 'hl1': 'Pata tras. E', 'hl2': 'Pé tras. E',
      'hr1': 'Pata tras. D', 'hr2': 'Pé tras. D'}
CH = {}  # personagens criados: id -> {'id','name','parts'}


def data_dir():
    base = os.environ.get('MB_DATA') or os.path.join(os.environ.get('APPDATA') or os.path.expanduser('~/.config'), 'MexeBoneco')
    os.makedirs(base, exist_ok=True)
    return base


def save_chars():
    with open(os.path.join(data_dir(), 'personagens.json'), 'w', encoding='utf-8') as f:
        json.dump(list(CH.values()), f)


def load_chars():
    try:
        with open(os.path.join(data_dir(), 'personagens.json'), encoding='utf-8') as f:
            for c in json.load(f):
                CH[c['id']] = c
    except (OSError, ValueError):
        pass


SHAPES = {'linha', 'oval', 'rect', 'circulo', 'img', 'nenhum'}
def clean_char(d):
    """Valida e limpa um personagem vindo de arquivo (de um amigo, por exemplo)."""
    if not isinstance(d, dict) or d.get('formato') != 'mexe-personagem': raise ValueError('Este arquivo não é um personagem do Mexe-Boneco.')
    parts = d.get('parts')
    if not isinstance(parts, list) or not 1 <= len(parts) <= 200: raise ValueError('O personagem não tem partes válidas.')
    def num(v, lo, hi, df):
        return min(hi, max(lo, float(v))) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else df
    out, seen = [], set()
    for x in parts:
        if not isinstance(x, dict): raise ValueError('Estrutura de partes inválida.')
        i, p = str(x.get('id', ''))[:20], str(x.get('p', 'r'))[:20]
        if not i or i == 'r' or i in seen or (p != 'r' and p not in seen): raise ValueError('A estrutura de ossos do personagem é inválida.')
        seen.add(i); c = str(x.get('c', '#2a9d8f')); c = c if QColor(c).isValid() else '#2a9d8f'
        sh = x.get('sh') if x.get('sh') in SHAPES else 'linha'
        part = dict(id=i, n=str(x.get('n', i))[:20], p=p, len=num(x.get('len'), 1, 2000, 40), ang=num(x.get('ang'), -20, 20, 0.0),
                    w=num(x.get('w'), 1, 80, 9), c=c, sh=sh, rad=num(x.get('rad'), 1, 120, 18), face=int(num(x.get('face'), 0, 2, 0)),
                    z=num(x.get('z'), -1000, 1000, 0), lock=bool(x.get('lock')))
        if sh == 'img':
            im = x.get('img')
            try: ok = isinstance(im, str) and not QImage.fromData(base64.b64decode(im)).isNull()
            except ValueError: ok = False
            if ok: part.update(img=im, sz=num(x.get('sz'), 1, 2000, 100), t=num(x.get('t'), -1, 2, 1.0), rot=num(x.get('rot'), -360, 360, 0),
                               r0=num(x.get('r0'), -20, 20, 0.0), flip=bool(x.get('flip')), ox=num(x.get('ox'), -2000, 2000, 0.0), oy=num(x.get('oy'), -2000, 2000, 0.0))
            else: part['sh'] = 'linha'
        out.append(part)
    return {'name': str(d.get('name') or 'Personagem')[:16], 'parts': out}


def char_norm(c): return json.dumps(clean_char({'formato': 'mexe-personagem', 'name': c['name'], 'parts': c['parts']}), sort_keys=True)
def char_json(c):
    d = json.loads(char_norm(c)); d.update(formato='mexe-personagem', v=1); return json.dumps(d)


def is_cu(k): return k[:1] == 'c' and k[1:].isdigit()
def is_sk(k): return k in SK or is_cu(k)
def bones_of(k):
    if k in SK: return SK[k]
    return [(x['id'], x['p'], x['len'], x['ang'], bool(x.get('lock'))) for x in CH[int(k[1:])]['parts']]
def def_a(k): return {b[0]: b[3] for b in bones_of(k)}
def kind_name(k): return PROPS[k][0] if k in PROPS else ('Boneco' if k == 'boneco' else 'Gato' if k == 'gato' else CH[int(k[1:])]['name'])
def kind_h(k):
    if k in PROPS: return PROPS[k][2]
    o = fk({'a': def_a(k)}, bones_of(k))
    return max(0, round(max(v['y1'] for n, v in o.items() if n != 'r')))
def rnd(i):
    """Número pseudo-aleatório fixo (0 a 1) para o cenário: o mesmo lugar sempre tem a mesma decoração."""
    h = (int(i) * 374761393 + 668265263) & 0xffffffff; h = ((h ^ (h >> 13)) * 1274126177) & 0xffffffff
    return (h ^ (h >> 16)) / 4294967295
def da(x, y): return (y - x + PI) % (2 * PI) - PI


def fk(q, bones):
    o = {'r': {'abs': 0.0, 'x1': 0.0, 'y1': 0.0}}
    for b in bones:
        n, par, ln, a0 = b[:4]; lock = len(b) > 4 and b[4]   # parte intocável: sempre na posição de repouso
        P = o[par]
        ab = P['abs'] + (a0 if lock else q['a'].get(n, a0))
        x0, y0 = (0.0, 0.0) if par == 'r' else (P['x1'], P['y1'])
        o[n] = {'x0': x0, 'y0': y0, 'x1': x0 + math.sin(ab) * ln, 'y1': y0 + math.cos(ab) * ln, 'abs': ab}
    return o


def chain_of(bones, bone, n):
    """Osso arrastado e seus ancestrais (no máximo n ossos), do mais próximo da raiz ao arrastado."""
    par = {b[0]: b[1] for b in bones}; lock = {b[0]: len(b) > 4 and b[4] for b in bones}; chain, cur = [], bone
    for _ in range(n):
        chain.insert(0, cur)
        if par[cur] == 'r' or lock.get(par[cur]): break  # a cadeia para numa parte intocável
        cur = par[cur]
    return chain


def solve_ik(q, bones, chain, tx, ty):
    """Cinemática inversa (método FABRIK): move a ponta da cadeia até (tx, ty) em coordenadas locais.
    A base da cadeia fica fixa, os comprimentos dos ossos são mantidos e o alvo é limitado ao alcance máximo."""
    o = fk(q, bones); first = chain[0]; p0 = (o[first]['x0'], o[first]['y0'])
    pts = [p0] + [(o[b]['x1'], o[b]['y1']) for b in chain]; n = len(chain)
    L = [max(1e-6, math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1])) for i in range(n)]
    def place(a, b, l):
        dx, dy = b[0] - a[0], b[1] - a[1]; d = math.hypot(dx, dy) or 1e-9
        return (a[0] + dx / d * l, a[1] + dy / d * l)
    d = math.hypot(tx - p0[0], ty - p0[1])
    if d >= sum(L):  # fora de alcance: estica a cadeia em direção ao alvo
        ux, uy = (tx - p0[0]) / d, (ty - p0[1]) / d; acc = 0; pts = [p0]
        for l in L: acc += l; pts.append((p0[0] + ux * acc, p0[1] + uy * acc))
    else:
        for _ in range(32):
            pts[n] = (tx, ty)
            for i in range(n - 1, -1, -1): pts[i] = place(pts[i + 1], pts[i], L[i])
            pts[0] = p0
            for i in range(1, n + 1): pts[i] = place(pts[i - 1], pts[i], L[i - 1])
            if math.hypot(pts[n][0] - tx, pts[n][1] - ty) < 0.01: break
    parent = next(b[1] for b in bones if b[0] == first); pa = o[parent]['abs']
    for i, b in enumerate(chain):
        ab = math.atan2(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1])
        q['a'][b] = ab - pa; pa = ab


def W(q, x, y):
    c, s = math.cos(q['r']), math.sin(q['r'])
    return q['x'] + (x * c - y * s) * q['s'], q['y'] + (x * s + y * c) * q['s']


def bounce(u):
    n, d = 7.5625, 2.75
    if u < 1 / d: return n * u * u
    if u < 2 / d: u -= 1.5 / d; return n * u * u + .75
    if u < 2.5 / d: u -= 2.25 / d; return n * u * u + .9375
    u -= 2.625 / d; return n * u * u + .984375
EASE = {'lin': lambda u: u, 'io': lambda u: 2 * u * u if u < .5 else 1 - (-2 * u + 2) ** 2 / 2, 'bounce': bounce}

# ---------------- imagens ----------------
_IMG, _MIP = {}, {}
def qimg(s):
    if s not in _IMG: _IMG[s] = QImage.fromData(base64.b64decode(s))
    return _IMG[s]
def to_b64(im):
    from PySide6.QtCore import QBuffer, QIODevice
    b = QBuffer(); b.open(QIODevice.OpenModeFlag.WriteOnly); im.save(b, 'PNG')
    return base64.b64encode(bytes(b.data())).decode()
def mip(s, tw):
    im = qimg(s); lv, w = 0, im.width()
    while w / 2 >= tw and lv < 6: w /= 2; lv += 1
    if not lv: return im
    if (s, lv) not in _MIP:
        _MIP[(s, lv)] = im.scaledToWidth(max(1, im.width() >> lv), Qt.TransformationMode.SmoothTransformation)
    return _MIP[(s, lv)]


# ---------------- desenho ----------------
def st(p, fill=None, line=INK, w=4):
    p.setPen(QPen(QColor(line), w, *PEN) if line else Qt.PenStyle.NoPen)
    p.setBrush(QColor(fill) if fill else Qt.BrushStyle.NoBrush)
def circ(p, x, y, r): p.drawEllipse(QPointF(x, y), r, r)
def seg(p, a, b, c, d): p.drawLine(QPointF(a, b), QPointF(c, d))
def poly(p, pts): p.drawPolygon(QPolygonF([QPointF(*a) for a in pts]))
def rect(p, x, y, w, h): p.drawRect(QRectF(x, y, w, h))


def draw_parts(p, parts, q):
    o = fk(q, [(x['id'], x['p'], x['len'], x['ang'], bool(x.get('lock'))) for x in parts])
    for x in sorted(parts, key=lambda z: z['z']):
        e = o[x['id']]; sh = x['sh']
        if sh == 'nenhum': continue  # osso invisível (só articulação)
        if sh == 'img':
            if not x.get('img'): continue
            im = qimg(x['img'])
            if im.isNull(): continue
            t = x.get('t', 1.0)
            k = x['sz'] / max(im.width(), im.height())
            ox, oy = x.get('ox', 0), x.get('oy', 0); ca, sa = math.cos(e['abs']), math.sin(e['abs'])  # deslocamento nos eixos da parte
            p.save(); p.translate(e['x0'] + (e['x1'] - e['x0']) * t + ox * ca + oy * sa, e['y0'] + (e['y1'] - e['y0']) * t - ox * sa + oy * ca)
            p.rotate(-rd(e['abs'] - x.get('r0', 0)) + x.get('rot', 0))
            if x.get('flip'): p.scale(-1, 1)
            tr = p.worldTransform(); tw = im.width() * k * math.hypot(tr.m11(), tr.m12())
            w, h = im.width() * k, im.height() * k
            p.drawImage(QRectF(-w / 2, -h / 2, w, h), mip(x['img'], tw))
            p.restore(); continue
        if sh in ('oval', 'rect'):
            p.save(); p.translate((e['x0'] + e['x1']) / 2, (e['y0'] + e['y1']) / 2); p.rotate(rd(PI / 2 - e['abs']))
            st(p, x['c'], INK, 3)
            if sh == 'oval': p.drawEllipse(QPointF(0, 0), x['len'] / 2 + x['w'] * .25, x['w'] / 2)
            else: rect(p, -x['len'] / 2 - x['w'] * .2, -x['w'] / 2, x['len'] + x['w'] * .4, x['w'])
            p.restore(); continue
        st(p, None, x['c'], x['w']); seg(p, e['x0'], e['y0'], e['x1'], e['y1'])
        if sh == 'circulo':
            R = x['rad']; cx_, cy_ = e['x1'] + math.sin(e['abs']) * R * .7, e['y1'] + math.cos(e['abs']) * R * .7
            st(p, x['c'], INK, 3); circ(p, cx_, cy_, R)
            f = int(x.get('face', 0))
            if f:
                p.save(); p.translate(cx_, cy_); p.rotate(rd(PI - e['abs'] if f == 1 else PI / 2 - e['abs']))
                ex = [(-R * .4, -R * .1), (R * .4, -R * .1)] if f == 1 else [(R * .4, -R * .2), (-R * .2, -R * .2)]
                st(p, INK, None)
                for a, b in ex: circ(p, a, b, max(2, R * .13))
                st(p, None, INK, 2.5)
                if f == 1: p.drawArc(QRectF(-R * .35, R * .25 - R * .35, R * .7, R * .7), int(-.25 * 16 * 180 / PI), int(-(PI - .5) * 16 * 180 / PI))
                else: seg(p, R * .2, R * .4, R * .7, R * .35)
                p.restore()


def d_boneco(p, app, ob, q):
    o = fk(q, SK['boneco']); ch = app.ch
    for n, *_ in SK['boneco']:
        if n == 'head': continue
        e = o[n]; st(p, None, ch, 9); seg(p, e['x0'], e['y0'], e['x1'], e['y1'])
    h = o['head']; hx, hy = h['x1'] + math.sin(h['abs']) * 16, h['y1'] + math.cos(h['abs']) * 16
    st(p, None, ch, 9); seg(p, h['x0'], h['y0'], h['x1'], h['y1'])
    st(p, app.bg, ch, 6); circ(p, hx, hy, 19)
    st(p, ch, None)
    px, py = math.cos(h['abs']), -math.sin(h['abs'])
    for s in (-1, 1): circ(p, hx + px * 7 * s + math.sin(h['abs']) * 4, hy + py * 7 * s + math.cos(h['abs']) * 4, 2.6)


def d_gato(p, app, ob, q):
    o = fk(q, SK['gato']); F, D = '#e9893a', '#c06a22'
    def L(n, w, c): e = o[n]; st(p, None, c, w); seg(p, e['x0'], e['y0'], e['x1'], e['y1'])
    for n, w in (('fr1', 8), ('fr2', 7), ('hr1', 9), ('hr2', 7)): L(n, w, D)
    for n, w, c in (('t1', 8, F), ('t2', 7, F), ('body', 26, F), ('neck', 15, F), ('fl1', 8, F), ('fl2', 7, F), ('hl1', 10, F), ('hl2', 7, F)): L(n, w, c)
    h = o['head']; hx, hy = h['x1'] + math.sin(h['abs']) * 6, h['y1'] + math.cos(h['abs']) * 6
    p.save(); p.translate(hx, hy); p.rotate(rd(PI / 2 - h['abs'])); st(p, F, INK, 3)
    for t in ((-10, -8, -8, -23, 0, -12), (2, -12, 9, -22, 12, -6)): poly(p, [(t[0], t[1]), (t[2], t[3]), (t[4], t[5])])
    circ(p, 0, 0, 14); st(p, INK, None); circ(p, 5, -3, 2.4); circ(p, -3, -3, 2.4); st(p, '#ff8fab', None); circ(p, 12, 2, 2)
    p.restore()


def d_prop(p, app, ob, q):
    k = ob['k']
    if k == 'bola':
        st(p, '#ff5d3a'); circ(p, 0, 0, 22); st(p, None); seg(p, -22, 0, 22, 0)
        pa = QPainterPath(QPointF(0, -22)); pa.quadTo(14, 0, 0, 22); p.drawPath(pa)
    elif k == 'caixa':
        st(p, '#d9a15b'); rect(p, -24, -24, 48, 48); seg(p, -24, -24, 24, 24); seg(p, 24, -24, -24, 24)
    elif k == 'arvore':
        st(p, '#8b5a2b'); rect(p, -9, 0, 18, 50); st(p, '#3fa34d')
        for c in ((0, -32, 36), (-26, -6, 26), (26, -6, 26)): circ(p, *c)
    elif k == 'casa':
        st(p, '#ffd6a5'); rect(p, -45, -5, 90, 55); st(p, '#ff5d3a'); poly(p, [(-55, -5), (0, -55), (55, -5)])
        st(p, '#8b5a2b'); rect(p, -9, 20, 18, 30)
    elif k == 'sol':
        st(p, None)
        for i in range(8): a = i * PI / 4; seg(p, math.cos(a) * 30, math.sin(a) * 30, math.cos(a) * 42, math.sin(a) * 42)
        st(p, '#ffb703'); circ(p, 0, 0, 24)
    elif k == 'nuvem':
        cs = ((-24, 5, 18), (0, -6, 24), (24, 5, 18)); st(p, None)
        for c in cs: circ(p, *c)
        st(p, '#ffffff', None)
        for c in cs: circ(p, *c)
        rect(p, -24, -1, 48, 22)
    elif k == 'estrela':
        st(p, '#ffb703'); poly(p, [(math.cos(-PI / 2 + i * PI / 5) * (12 if i % 2 else 28), math.sin(-PI / 2 + i * PI / 5) * (12 if i % 2 else 28)) for i in range(10)])
    elif k == 'coracao':
        st(p, '#ff4d6d'); pa = QPainterPath(QPointF(0, 22)); pa.cubicTo(-36, -2, -24, -30, 0, -12); pa.cubicTo(24, -30, 36, -2, 0, 22); p.drawPath(pa)
    elif k == 'balao':
        st(p, '#ffffff'); poly(p, [(-14, 22), (-26, 46), (6, 26)]); p.drawEllipse(QRectF(-64, -28, 128, 56))
        st(p, '#ffffff', None); rect(p, -14, 20, 18, 6)
        f = QFont(); f.setPixelSize(16); f.setBold(True); p.setFont(f); p.setPen(QColor(INK))
        p.drawText(QRectF(-58, -14, 116, 28), Qt.AlignmentFlag.AlignCenter, ob.get('t', ''))


def draw_kind(p, app, ob, q):
    k = ob['k']
    if k == 'boneco': d_boneco(p, app, ob, q)
    elif k == 'gato': d_gato(p, app, ob, q)
    elif k in PROPS: d_prop(p, app, ob, q)
    elif is_cu(k) and int(k[1:]) in CH: draw_parts(p, CH[int(k[1:])]['parts'], q)


class Stage(QWidget):
    """Palco: mundo sem limites. A visão do usuário (livre) é independente da câmera da animação."""
    def __init__(s, m):
        super().__init__(); s.m = m; s.setMinimumSize(320, 200); s.drag = None; s.pan = None; s.camd = None
        s.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding); s.setMouseTracking(True)
        s.tr = QTransform(); s.inv = QTransform()
    def fit(s): return min(s.width() / 640, s.height() / 400)
    def make_tr(s):
        m = s.m; w, h = s.width(), s.height(); t = QTransform()
        if m.thru:   # vendo pela câmera da animação: o que o vídeo mostra
            sc = s.fit(); t.translate((w - 640 * sc) / 2, (h - 400 * sc) / 2); t.scale(sc, sc); t.translate(320, 200)
            t.scale(m.cam['z'], m.cam['z']); t.translate(-m.cam['x'], -m.cam['y'])
        else:
            if m.vz is None: m.vz = s.fit()
            t.translate(w / 2, h / 2); t.scale(m.vz, m.vz); t.translate(-m.vx, -m.vy)
        s.tr = t; s.inv = t.inverted()[0]; m.pxu = 1 / math.hypot(t.m11(), t.m12())
    def geo(s):
        s.make_tr(); sc = math.hypot(s.tr.m11(), s.tr.m12()); return sc, s.tr.dx(), s.tr.dy()
    def world(s, e):
        s.make_tr(); q = s.inv.map(e.position()); return q.x(), q.y()
    def paintEvent(s, e):
        m = s.m; p = QPainter(s); p.setRenderHints(RH.Antialiasing | RH.SmoothPixmapTransform)
        p.fillRect(s.rect(), QColor('#101114')); s.make_tr()
        if m.thru:
            sc = s.fit(); p.setClipRect(QRectF((s.width() - 640 * sc) / 2, (s.height() - 400 * sc) / 2, 640 * sc, 400 * sc)); view = m.cam_rect()
        else:
            a = s.inv.map(QPointF(0, 0)); b = s.inv.map(QPointF(s.width(), s.height())); view = (a.x(), a.y(), b.x(), b.y())
        p.setWorldTransform(s.tr)
        m.paint_scene(p, m.cur, not m.playing and not m.cam_mode, m.sel, s.drag, None, view, not m.thru)
    def mousePressEvent(s, e):
        m = s.m; x, y = s.world(e); b = e.button(); pe = e.position()
        if b in (Qt.MouseButton.MiddleButton, Qt.MouseButton.RightButton) and not m.thru: s.pan = (pe.x(), pe.y(), m.vx, m.vy); return
        if b != Qt.MouseButton.LeftButton or m.playing: return
        if m.cam_mode: s.camd = (x, y); return
        s.drag = m.on_press(x, y)
        if not s.drag and not m.thru: s.pan = (pe.x(), pe.y(), m.vx, m.vy)
        s.update()
    def mouseMoveEvent(s, e):
        m = s.m; pe = e.position()
        if s.pan: m.vx = s.pan[2] - (pe.x() - s.pan[0]) / m.vz; m.vy = s.pan[3] - (pe.y() - s.pan[1]) / m.vz; s.update(); return
        x, y = s.world(e)
        if s.camd: m.cam['x'] += x - s.camd[0]; m.cam['y'] += y - s.camd[1]; s.camd = (x, y); s.update()
        elif s.drag: m.on_move(s.drag, x, y, bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier)); s.update()
        elif not m.playing and not m.cam_mode:
            h = m.nearest_handle(x, y)
            if h != m.hover: m.hover = h; s.update()
    def mouseReleaseEvent(s, e):
        if s.pan: s.pan = None
        if s.camd: s.camd = None; s.m.cam_commit()
        if s.drag: s.drag = None; s.m.on_release()
        s.update()
    def wheelEvent(s, e):
        m = s.m; f = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15
        if m.cam_mode: m.cam_zoom(f)                      # zoom da câmera da animação
        elif not m.thru:                                  # zoom da visão do usuário, em torno do mouse
            wx, wy = s.world(e); pe = e.position(); nz = max(.05, min(8.0, m.vz * f)); m.vz = nz
            m.vx = wx - (pe.x() - s.width() / 2) / nz; m.vy = wy - (pe.y() - s.height() / 2) / nz
        m.upd_zoomlab(); s.update()


# ================= visual: ícones, tema, seções e linha do tempo =================
UI_ACC, UI_TXT, UI_MUTE = '#ff7a2f', '#e4e7ec', '#8f96a1'
QSS = """
* { font-family: "Segoe UI", "Inter", "Noto Sans", "DejaVu Sans", sans-serif; font-size: 13px; }
QMainWindow, QDialog { background: #1c1e22; }
QWidget#panel, QFrame#topbar { background: #24272c; }
QLabel { background: transparent; }
QLabel#ph { color: #8f96a1; font-size: 11px; font-weight: 700; letter-spacing: 1px; }
QLabel#muted { color: #8f96a1; }
QLabel#title { font-size: 15px; font-weight: 700; padding: 2px 4px 6px 4px; }
QMenuBar { background: #1c1e22; } QMenuBar::item { padding: 5px 10px; border-radius: 5px; } QMenuBar::item:selected { background: #2d3138; }
QMenu { background: #2d3138; border: 1px solid #3a3f48; padding: 5px; border-radius: 8px; }
QMenu::item { padding: 6px 24px 6px 14px; border-radius: 5px; } QMenu::item:selected { background: #ff7a2f; color: #ffffff; }
QMenu::separator { height: 1px; background: #3a3f48; margin: 5px 8px; }
QPushButton { background: #2d3138; border: none; border-radius: 7px; padding: 6px 12px; color: #e4e7ec; }
QPushButton:hover { background: #3a3f48; } QPushButton:pressed { background: #444a55; }
QPushButton:disabled { color: #6c717a; background: #26292e; }
QPushButton:checked { background: #ff7a2f; color: #ffffff; }
QPushButton#go { background: #ff7a2f; color: #ffffff; font-weight: 600; } QPushButton#go:hover { background: #ff8d4a; } QPushButton#go:pressed { background: #e86a22; }
QPushButton#key { color: #ff9a5c; font-weight: 600; }
QPushButton#danger { background: #3a2427; color: #ff8585; } QPushButton#danger:hover { background: #4b2c30; }
QPushButton#ic { padding: 4px; min-width: 30px; max-width: 30px; min-height: 30px; max-height: 30px; background: transparent; }
QPushButton#ic:hover { background: #3a3f48; } QPushButton#ic:checked { background: #ff7a2f; }
QPushButton#sec { background: transparent; text-align: left; color: #8f96a1; font-size: 11px; font-weight: 700; padding: 8px 4px; border-radius: 5px; }
QPushButton#sec:hover { color: #e4e7ec; } QPushButton#sec:checked { background: transparent; color: #aab0ba; }
QToolButton#lib { background: #2d3138; border: none; border-radius: 9px; color: #c9ced6; font-size: 11px; padding: 6px 2px 4px 2px; }
QToolButton#lib:hover { background: #3a3f48; color: #ffffff; } QToolButton#lib:pressed { background: #ff7a2f; }
QToolButton#mini { background: #1c1e22; border-radius: 6px; border: none; } QToolButton#mini:hover { background: #ff7a2f; }
QLineEdit { background: #17181b; border: 1px solid #32363d; border-radius: 6px; padding: 5px 8px; selection-background-color: #ff7a2f; }
QLineEdit:focus { border: 1px solid #ff7a2f; }
QListWidget { background: #17181b; border: 1px solid #32363d; border-radius: 8px; padding: 3px; outline: 0; }
QListWidget::item { padding: 3px 6px; border-radius: 4px; } QListWidget::item:selected { background: #ff7a2f; color: #ffffff; }
QScrollArea { border: none; background: transparent; } QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { width: 10px; background: transparent; margin: 0; } QScrollBar::handle:vertical { background: #3a3f48; border-radius: 4px; min-height: 28px; margin: 2px; }
QScrollBar::handle:vertical:hover { background: #4b525d; } QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; }
QScrollBar:horizontal { height: 10px; background: transparent; } QScrollBar::handle:horizontal { background: #3a3f48; border-radius: 4px; min-width: 28px; margin: 2px; }
QSplitter::handle { background: #15161a; } QSplitter::handle:hover { background: #ff7a2f; }
QFrame#vl { background: #3a3f48; max-width: 1px; min-width: 1px; }
QToolTip { background: #2d3138; color: #e4e7ec; border: 1px solid #3a3f48; padding: 4px 6px; border-radius: 4px; }
QCheckBox { spacing: 8px; }
QPushButton { min-height: 20px; } QSpinBox, QDoubleSpinBox, QComboBox { min-height: 24px; } QLineEdit { min-height: 22px; }
QPushButton#ic { min-height: 30px; }
"""


def draw_icon(p, n):
    """Ícones de traço simples (24x24), todos no mesmo estilo."""
    L = lambda a, b, c, d: p.drawLine(QPointF(a, b), QPointF(c, d))
    C_ = lambda x, y, r: p.drawEllipse(QPointF(x, y), r, r)
    R_ = lambda x, y, w, h, r=3: p.drawRoundedRect(QRectF(x, y, w, h), r, r)
    def path(*pts, close=False, fill=False):
        pp = QPainterPath(QPointF(*pts[0]))
        for q in pts[1:]: pp.lineTo(QPointF(*q))
        if close: pp.closeSubpath()
        if not fill: p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(pp)
    if n == 'boneco': C_(12, 6, 3); L(12, 9, 12, 16); L(6.5, 11.5, 17.5, 11.5); L(12, 16, 8, 21); L(12, 16, 16, 21)
    elif n == 'user_plus': C_(10, 7, 3.2); L(10, 10.5, 10, 17); L(5, 12.5, 15, 12.5); L(10, 17, 6.5, 21); L(10, 17, 13.5, 21); L(19, 4, 19, 10); L(16, 7, 22, 7)
    elif n == 'gato': path((5, 20), (5, 9), (8, 4), (11, 8), (13, 8), (16, 4), (19, 9), (19, 20), close=True); C_(9.5, 13, .5); C_(14.5, 13, .5)
    elif n == 'bola': C_(12, 12, 8); L(4, 12, 20, 12); pp = QPainterPath(QPointF(12, 4)); pp.quadTo(17, 12, 12, 20); p.drawPath(pp)
    elif n == 'caixa': R_(4, 6, 16, 14, 2); L(4, 11, 20, 11); L(12, 6, 12, 11)
    elif n == 'arvore': C_(12, 9, 5.5); L(12, 14.5, 12, 21); L(8.5, 21, 15.5, 21)
    elif n == 'casa': path((4, 11), (12, 4), (20, 11)); R_(6, 11, 12, 9, 1); R_(10.5, 14, 3, 6, .6)
    elif n == 'sol':
        C_(12, 12, 3.8)
        for i in range(8): a = i * PI / 4; L(12 + math.cos(a) * 6.5, 12 + math.sin(a) * 6.5, 12 + math.cos(a) * 9.5, 12 + math.sin(a) * 9.5)
    elif n == 'nuvem':
        pp = QPainterPath(); pp.addEllipse(QPointF(8, 14), 3.8, 3.8); pp.addEllipse(QPointF(13, 11), 4.8, 4.8); pp.addEllipse(QPointF(17, 14.5), 3.5, 3.5); pp.addRect(QRectF(8, 14, 9, 4.3))
        p.setBrush(Qt.BrushStyle.NoBrush); p.drawPath(pp.simplified())
    elif n == 'estrela': path(*[(12 + math.cos(-PI / 2 + i * PI / 5) * (9.5 if i % 2 == 0 else 4.2), 12.5 + math.sin(-PI / 2 + i * PI / 5) * (9.5 if i % 2 == 0 else 4.2)) for i in range(10)], close=True)
    elif n == 'coracao': pp = QPainterPath(QPointF(12, 20)); pp.cubicTo(2, 13, 4.5, 5, 12, 9.5); pp.cubicTo(19.5, 5, 22, 13, 12, 20); p.drawPath(pp)
    elif n == 'balao': R_(3, 5, 18, 12, 4); path((8, 17), (7, 21), (12, 17))
    elif n == 'plus': L(12, 5, 12, 19); L(5, 12, 19, 12)
    elif n == 'camera': R_(3, 7, 13, 11, 2.5); path((16, 11), (21, 8), (21, 17), (16, 14), close=True)
    elif n == 'eye': pp = QPainterPath(QPointF(2, 12)); pp.quadTo(12, 2, 22, 12); pp.quadTo(12, 22, 2, 12); p.drawPath(pp); C_(12, 12, 3)
    elif n == 'center': C_(12, 12, 5.5); L(12, 2.5, 12, 6.5); L(12, 17.5, 12, 21.5); L(2.5, 12, 6.5, 12); L(17.5, 12, 21.5, 12)
    elif n == 'grid':
        R_(4, 4, 16, 16, 2)
        for k in (9.3, 14.7): L(k, 4, k, 20); L(4, k, 20, k)
    elif n == 'play': path((8, 5), (19, 12), (8, 19), close=True, fill=True)
    elif n == 'pause': p.drawRect(QRectF(7, 5, 3.6, 14)); p.drawRect(QRectF(13.4, 5, 3.6, 14))
    elif n == 'first': L(6, 5, 6, 19); path((19, 5), (9, 12), (19, 19), close=True, fill=True)
    elif n == 'loop': p.setBrush(Qt.BrushStyle.NoBrush); R_(4, 7, 16, 10, 5); p.setBrush(p.pen().color()); path((15.5, 3.5), (19, 7), (15.5, 10.5), close=True, fill=True)
    elif n == 'key': path((12, 4), (20, 12), (12, 20), (4, 12), close=True)
    elif n == 'trash': L(5, 7, 19, 7); R_(7, 7, 10, 13, 2); L(10, 4, 14, 4); L(10, 11, 10, 16); L(14, 11, 14, 16)
    elif n == 'panel_l': R_(3, 5, 18, 14, 2.5); L(9, 5, 9, 19)
    elif n == 'panel_r': R_(3, 5, 18, 14, 2.5); L(15, 5, 15, 19)
    elif n == 'edit': path((5, 19), (6, 14.5), (16, 4.5), (19.5, 8), (9.5, 18), close=True)
    elif n == 'zin': C_(11, 11, 6); L(16, 16, 20, 20); L(8, 11, 14, 11); L(11, 8, 11, 14)
    elif n == 'zout': C_(11, 11, 6); L(16, 16, 20, 20); L(8, 11, 14, 11)
    elif n == 'cd': path((7, 10), (12, 15), (17, 10))
    elif n == 'cr': path((10, 7), (15, 12), (10, 17))
    elif n == 'scene': path((3, 19), (9, 9), (13, 15), (16, 11), (21, 19), close=True); C_(17, 6, 2)
    else: C_(12, 12, 8)


_IC = {}
def icon(name, col='#c3c8d0', on='#ffffff'):
    k = (name, col, on)
    if k not in _IC:
        ic = QIcon()
        for c, state in ((col, QIcon.State.Off), (on, QIcon.State.On)):
            pm = QPixmap(48, 48); pm.fill(Qt.GlobalColor.transparent); pm.setDevicePixelRatio(2)
            p = QPainter(pm); p.setRenderHint(RH.Antialiasing); p.setPen(QPen(QColor(c), 1.8, *PEN)); p.setBrush(QColor(c) if name in ('play', 'pause', 'first', 'loop') else Qt.BrushStyle.NoBrush)
            draw_icon(p, name); p.end(); ic.addPixmap(pm, QIcon.Mode.Normal, state)
        _IC[k] = ic
    return _IC[k]


class Section(QWidget):
    """Seção que se expande e recolhe (usada na biblioteca e nas propriedades)."""
    def __init__(s, title, expanded=True):
        super().__init__(); v = QVBoxLayout(s); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(0)
        s.head = QPushButton(title.upper()); s.head.setObjectName('sec'); s.head.setCheckable(True); v.addWidget(s.head)
        s.body = QWidget(); s.lay = QVBoxLayout(s.body); s.lay.setContentsMargins(4, 2, 4, 10); s.lay.setSpacing(7); v.addWidget(s.body)
        s.head.toggled.connect(s.set_open); s.head.setChecked(expanded); s.set_open(expanded)
    def set_open(s, on): s.body.setVisible(on); s.head.setIcon(icon('cd' if on else 'cr', UI_MUTE, UI_MUTE))


class Track(QWidget):
    """Timeline: uma trilha para a câmera e uma para cada objeto, com régua e cabeça de reprodução."""
    LW, RULER, RH = 160, 28, 26
    def __init__(s, m): super().__init__(); s.m = m; s.scrub = False; s.setMinimumHeight(60)
    def rows(s): return [None] + list(s.m.OB)           # None = câmera da animação
    def sync(s): s.setMinimumHeight(s.RULER + s.RH * len(s.rows()) + 8)
    def x0(s): return s.LW + 14
    def x1(s): return max(s.x0() + 20, s.width() - 18)
    def pos(s, t): return s.x0() + t / max(1, s.m.N - 1) * (s.x1() - s.x0())
    def frame_at(s, x): return max(0, min(s.m.N - 1, round((x - s.x0()) / max(1, s.x1() - s.x0()) * (s.m.N - 1))))
    def obj_keys(s, ob):
        """Quadros em que o objeto realmente mudou (os que aparecem como losangos na trilha dele)."""
        i, prev, out = ob['id'], ob['b'], []
        for k in s.m.K:
            if i in k['p'] and k['t'] >= ob.get('f0', 0):
                if k['p'][i] != prev: out.append(k['t'])
                prev = k['p'][i]
        return out
    def diamond(s, p, x, y, r, col):
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(col)); p.drawPolygon(QPolygonF([QPointF(x, y - r), QPointF(x + r, y), QPointF(x, y + r), QPointF(x - r, y)]))
    def paintEvent(s, e):
        m = s.m; p = QPainter(s); p.setRenderHints(RH.Antialiasing | RH.SmoothPixmapTransform)
        p.fillRect(s.rect(), QColor('#1c1e22')); p.fillRect(QRectF(0, 0, s.LW, s.height()), QColor('#202328'))
        x0, x1 = s.x0(), s.x1(); N = m.N; step = 100
        for st_ in (1, 2, 5, 10, 20, 50):
            if (x1 - x0) / max(1, N - 1) * st_ >= 34: step = st_; break
        f = QFont(); f.setPixelSize(10); p.setFont(f)
        for t in list(range(0, N, step)) + ([N - 1] if (N - 1) % step else []):
            x = s.pos(t); p.setPen(QColor('#4a5059')); p.drawLine(QPointF(x, s.RULER - 8), QPointF(x, s.RULER)); p.setPen(QColor(UI_MUTE))
            p.drawText(QRectF(x - 18, 3, 36, 14), Qt.AlignmentFlag.AlignCenter, str(t + 1))
        p.setPen(QPen(QColor(UI_ACC), 2)); p.drawLine(QPointF(x0, s.RULER - 1), QPointF(x1, s.RULER - 1))   # duração da animação
        for i, r in enumerate(s.rows()):
            y = s.RULER + i * s.RH; sel = r is not None and r['id'] == m.sel
            if i % 2: p.fillRect(QRectF(s.LW, y, s.width() - s.LW, s.RH), QColor('#1f2126'))
            if sel: p.fillRect(QRectF(0, y, s.width(), s.RH), QColor(255, 122, 47, 34))
            if r is None: nm, ic, keys, col = 'Câmera', 'camera', [k['t'] for k in m.CK], '#4c9aff'
            else:
                nm, ic, keys, col = kind_name(r['k']), ('boneco' if is_cu(r['k']) else r['k']), s.obj_keys(r), UI_ACC
                a, b = s.pos(r.get('f0', 0)), s.pos(m.N - 1 if r.get('f1') is None else r['f1'])
                p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(255, 122, 47, 70 if sel else 38)); p.drawRoundedRect(QRectF(a - 4, y + 8, b - a + 8, 10), 4, 4)
            p.drawPixmap(10, y + 6, icon(ic, '#c3c8d0').pixmap(14, 14))
            p.setPen(QColor(UI_TXT if sel else '#b4bac4')); p.setFont(QFont(p.font().family(), 9)); p.drawText(QRectF(32, y, s.LW - 58, s.RH), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, p.fontMetrics().elidedText(nm, Qt.TextElideMode.ElideRight, s.LW - 58))
            if len(keys) >= 2: p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(col)); p.drawEllipse(QPointF(s.LW - 12, y + s.RH / 2), 3, 3)   # objeto animado
            for t in keys: s.diamond(p, s.pos(t), y + s.RH / 2, 6, '#ffffff' if t == m.frame else col)
        x = s.pos(m.frame); p.setPen(QPen(QColor(UI_ACC), 2)); p.drawLine(QPointF(x, 0), QPointF(x, s.height()))
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(UI_ACC)); p.drawRoundedRect(QRectF(x - 16, 2, 32, 16), 5, 5)
        p.setPen(QColor('#ffffff')); f.setBold(True); p.setFont(f); p.drawText(QRectF(x - 16, 2, 32, 16), Qt.AlignmentFlag.AlignCenter, str(m.frame + 1))
    def row_at(s, y):
        i = int((y - s.RULER) // s.RH); return i if y >= s.RULER and 0 <= i < len(s.rows()) else None
    def mousePressEvent(s, e):
        x, y = e.position().x(), e.position().y(); m = s.m; i = s.row_at(y)
        if i is not None and x < s.LW:
            r = s.rows()[i]
            if r is not None: m.sel = r['id']; m.refresh()
            return
        if i is not None:
            r = s.rows()[i]
            for t in ([k['t'] for k in m.CK] if r is None else s.obj_keys(r)):
                if abs(x - s.pos(t)) < 8:
                    if r is not None: m.sel = r['id']
                    m.go(t); return
        if x >= s.LW: s.scrub = True; m.on_scrub(s.frame_at(x))
    def mouseMoveEvent(s, e):
        if s.scrub: s.m.on_scrub(s.frame_at(e.position().x()))
    def mouseReleaseEvent(s, e): s.scrub = False


# ---------------- janela principal ----------------
class Main(QMainWindow):
    def __init__(s):
        super().__init__(); s.setWindowTitle('Penguin Animator %s' % VERSION); s.resize(1360, 860)
        s.OB, s.uid, s.sel, s.K, s.cur = [], 1, None, [], {}
        s.N, s.fps, s.frame, s.playing, s.t0 = 48, 12, 0, False, 0.0
        s.bg, s.ch, s.busy, s.hover = '#ffffff', '#14213d', False, None
        s.CK, s.cam, s.cam_mode, s.thru = [], {'x': 320.0, 'y': 200.0, 'z': 1.0}, False, False   # câmera da animação
        s.vx, s.vy, s.vz, s.pxu = 320.0, 200.0, None, 1.0                                        # visão livre do usuário
        s.scn, s.grid_on = {'tipo': 'liso', 'img': None, 'sz': 1280}, True
        s.build_ui(); s.build_menu(); s.rebuild_lib()
        s.timer = QTimer(s); s.timer.timeout.connect(s.tick); s.new_scene()

    # ---- interface ----
    def build_ui(s):
        c = QWidget(); s.setCentralWidget(c); root = QVBoxLayout(c); root.setContentsMargins(0, 0, 0, 0)
        s.scrub = s.slider(0, 47, 0, s.on_scrub)   # interno: a linha do tempo é quem controla o quadro atual
        s.pw = {'left': 232, 'right': 290, 'tl': 230}; s._laid = False
        s.left, s.center, s.right, s.bottom = s.build_left(), s.build_center(), s.build_right(), s.build_timeline()
        s.hsplit = QSplitter(Qt.Orientation.Horizontal)
        for w in (s.left, s.center, s.right): s.hsplit.addWidget(w)
        s.hsplit.setStretchFactor(0, 0); s.hsplit.setStretchFactor(1, 1); s.hsplit.setStretchFactor(2, 0); s.hsplit.setCollapsible(1, False)
        s.vsplit = QSplitter(Qt.Orientation.Vertical); s.vsplit.addWidget(s.hsplit); s.vsplit.addWidget(s.bottom)
        s.vsplit.setStretchFactor(0, 1); s.vsplit.setStretchFactor(1, 0); s.vsplit.setCollapsible(0, False); root.addWidget(s.vsplit)
        for sp in (s.hsplit, s.vsplit): sp.setHandleWidth(5); sp.splitterMoved.connect(lambda *_: s.sync_panels())

    # -- peças reutilizáveis da interface --
    def ibtn(s, name, tip, fn=None, checkable=False):
        b = QPushButton(); b.setObjectName('ic'); b.setIcon(icon(name)); b.setIconSize(QSize(20, 20)); b.setToolTip(tip); b.setCheckable(checkable)
        if fn: (b.toggled if checkable else b.clicked).connect(fn)
        return b
    def tbtn(s, name, text, tip, checkable=False):
        b = QPushButton(' ' + text); b.setIcon(icon(name)); b.setIconSize(QSize(18, 18)); b.setToolTip(tip); b.setCheckable(checkable); return b
    def vline(s): f = QFrame(); f.setObjectName('vl'); f.setFixedHeight(20); return f
    def frow(s, label, *ws):
        w = QWidget(); h = QHBoxLayout(w); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(8); l = QLabel(label); l.setObjectName('muted'); l.setFixedWidth(120); h.addWidget(l)
        for i, x in enumerate(ws): h.addWidget(x, 1 if i == 0 else 0)
        return w
    def slider_row(s, lo, hi, v, cb, suf=''):
        sl = s.slider(lo, hi, v, cb); sp = QSpinBox(); sp.setRange(lo, hi); sp.setValue(v); sp.setSuffix(suf); sp.setFixedWidth(74)
        sl.valueChanged.connect(lambda x: (sp.blockSignals(True), sp.setValue(x), sp.blockSignals(False))); sp.valueChanged.connect(sl.setValue); return sl, sp

    def build_left(s):
        w = QWidget(); w.setObjectName('panel'); w.setMinimumWidth(200); v = QVBoxLayout(w); v.setContentsMargins(10, 8, 10, 8); v.setSpacing(8)
        hd = QHBoxLayout(); lab = QLabel('BIBLIOTECA'); lab.setObjectName('ph'); hd.addWidget(lab); hd.addStretch()
        hd.addWidget(s.ibtn('panel_l', 'Recolher a biblioteca', lambda: s.set_panel('left', False))); v.addLayout(hd)
        s.bnew = QPushButton(' Criar personagem'); s.bnew.setObjectName('go'); s.bnew.setIcon(icon('user_plus', '#ffffff')); s.bnew.setIconSize(QSize(20, 20))
        s.bnew.clicked.connect(lambda: s.open_editor(None)); v.addWidget(s.bnew)
        s.search = QLineEdit(); s.search.setPlaceholderText('Buscar objeto…'); s.search.setClearButtonEnabled(True); s.search.textChanged.connect(s.filter_lib); v.addWidget(s.search)
        sc = QScrollArea(); sc.setWidgetResizable(True); sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        s.libw = QWidget(); s.lib = QVBoxLayout(s.libw); s.lib.setContentsMargins(0, 0, 4, 0); s.lib.setSpacing(2); sc.setWidget(s.libw); v.addWidget(sc, 1)
        return w

    def build_center(s):
        w = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(0)
        bar = QFrame(); bar.setObjectName('topbar'); bar.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed); tb = QHBoxLayout(bar); tb.setContentsMargins(8, 6, 8, 6); tb.setSpacing(4)
        s.btn_left = s.ibtn('panel_l', 'Mostrar ou ocultar a biblioteca', lambda on: s.set_panel('left', on), True); tb.addWidget(s.btn_left); tb.addWidget(s.vline())
        s.bcam = s.tbtn('camera', 'Câmera', 'Editar a câmera da animação: arraste para mover e use a roda do mouse para o zoom', True); s.bcam.toggled.connect(s.set_cam_mode); tb.addWidget(s.bcam)
        s.bthru = s.tbtn('eye', 'Prévia', 'Ver pela câmera: mostra exatamente o que o vídeo exibirá', True); s.bthru.toggled.connect(s.set_thru); tb.addWidget(s.bthru)
        s.czoom = s.slider(20, 400, 100, s.on_czoom); s.czoom.setFixedWidth(80); s.czoom.setToolTip('Zoom da câmera da animação'); tb.addWidget(s.czoom)
        tb.addWidget(s.ibtn('key', 'Adicionar quadro-chave da câmera neste quadro', s.cam_key_here)); tb.addWidget(s.ibtn('trash', 'Remover o quadro-chave da câmera deste quadro', s.cam_key_del))
        tb.addWidget(s.vline())
        s.bscn = s.tbtn('scene', 'Cenário', 'Escolher o cenário do palco'); mn = QMenu(s)
        for nm, tp in (('Liso (cor de fundo)', 'liso'), ('Campo', 'campo'), ('Noite', 'noite'), ('Deserto', 'deserto'), ('Cidade', 'cidade')):
            mn.addAction(nm).triggered.connect(lambda _=0, t=tp: s.set_scn(t))
        mn.addSeparator(); mn.addAction('Imagem do computador…').triggered.connect(lambda: s.scn_image()); mn.addAction('Largura da imagem…').triggered.connect(lambda: s.scn_width())
        s.scn_menu = mn; s.bscn.setMenu(mn); tb.addWidget(s.bscn); tb.addStretch(1)
        tb.addWidget(s.ibtn('zout', 'Afastar a visão (zoom)', lambda: s.zoom_view(1 / 1.25)))
        s.zlab = QLabel('100%'); s.zlab.setObjectName('muted'); s.zlab.setFixedWidth(46); s.zlab.setAlignment(Qt.AlignmentFlag.AlignCenter); tb.addWidget(s.zlab)
        tb.addWidget(s.ibtn('zin', 'Aproximar a visão (zoom)', lambda: s.zoom_view(1.25)))
        tb.addWidget(s.ibtn('center', 'Centralizar a visão', s.center_view))
        s.chk_grid = s.ibtn('grid', 'Mostrar ou ocultar a grade', lambda v: (setattr(s, 'grid_on', v), s.stage.update()), True); s.chk_grid.blockSignals(True); s.chk_grid.setChecked(True); s.chk_grid.blockSignals(False); tb.addWidget(s.chk_grid)
        tb.addWidget(s.vline()); s.btn_right = s.ibtn('panel_r', 'Mostrar ou ocultar as propriedades', lambda on: s.set_panel('right', on), True); tb.addWidget(s.btn_right)
        v.addWidget(bar); s.stage = Stage(s); v.addWidget(s.stage, 1); return w

    def build_right(s):
        w = QWidget(); w.setObjectName('panel'); w.setMinimumWidth(240); o = QVBoxLayout(w); o.setContentsMargins(10, 8, 10, 8); o.setSpacing(8)
        hd = QHBoxLayout(); lab = QLabel('PROPRIEDADES'); lab.setObjectName('ph'); hd.addWidget(lab); hd.addStretch()
        hd.addWidget(s.ibtn('panel_r', 'Recolher as propriedades', lambda: s.set_panel('right', False))); o.addLayout(hd)
        sc = QScrollArea(); sc.setWidgetResizable(True); sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget(); iv = QVBoxLayout(inner); iv.setContentsMargins(0, 0, 4, 0); iv.setSpacing(2); sc.setWidget(inner); o.addWidget(sc, 1)
        s.nosel = QLabel('Nenhum objeto selecionado.\nClique em um objeto na cena\nou adicione um pela biblioteca.'); s.nosel.setObjectName('muted'); s.nosel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        s.nosel.setContentsMargins(0, 14, 0, 14); iv.addWidget(s.nosel)
        s.selp = QWidget(); sl = QVBoxLayout(s.selp); sl.setContentsMargins(0, 0, 0, 0); sl.setSpacing(2); s.sn = QLabel(); s.sn.setObjectName('title'); sl.addWidget(s.sn)
        t = Section('Transformar'); s.px, s.py = QDoubleSpinBox(), QDoubleSpinBox()
        for sp in (s.px, s.py): sp.setRange(-100000, 100000); sp.setDecimals(1); sp.setSingleStep(1)
        s.px.valueChanged.connect(lambda v: s.on_pos('x', v)); s.py.valueChanged.connect(lambda v: s.on_pos('y', v))
        s.sz, s.sz_n = s.slider_row(40, 500, 100, s.on_size, '%'); s.rt, s.rt_n = s.slider_row(-180, 180, 0, s.on_rot, '°')
        for lab_, ws in (('Posição X', (s.px,)), ('Posição Y', (s.py,)), ('Tamanho', (s.sz, s.sz_n)), ('Giro', (s.rt, s.rt_n))): t.lay.addWidget(s.frow(lab_, *ws))
        sl.addWidget(t)
        tm = Section('Tempo'); s.sp0 = QSpinBox(); s.sp0.setRange(1, 240); s.sp0.valueChanged.connect(s.on_life)
        s.sp1 = QSpinBox(); s.sp1.setRange(0, 240); s.sp1.setSpecialValueText('até o fim'); s.sp1.valueChanged.connect(s.on_life)
        tm.lay.addWidget(s.frow('Aparece no quadro', s.sp0)); tm.lay.addWidget(s.frow('Visível até', s.sp1))
        for txt, st_ in (('Aparecer a partir daqui', True), ('Sumir a partir daqui', False)):
            bt = QPushButton(txt); bt.clicked.connect(lambda _=0, v=st_: s.life_here(v)); tm.lay.addWidget(bt)
        sl.addWidget(tm)
        s.det = Section('Detalhes'); s.tx = QLineEdit(); s.tx.setMaxLength(24); s.tx.setPlaceholderText('Texto do balão'); s.tx.textChanged.connect(s.on_text); s.det.lay.addWidget(s.tx)
        s.bed = QPushButton(' Editar personagem'); s.bed.setIcon(icon('edit')); s.bed.clicked.connect(s.edit_sel); s.det.lay.addWidget(s.bed); sl.addWidget(s.det)
        s.bdel = QPushButton(' Remover da cena'); s.bdel.setObjectName('danger'); s.bdel.setIcon(icon('trash', '#ff8585')); s.bdel.clicked.connect(s.ask_remove); sl.addWidget(s.bdel)
        iv.addWidget(s.selp)
        ft = Section('Ferramentas de edição'); s.snap = QCheckBox('Ímã: encaixar no ponto mais próximo'); s.snap.setChecked(True); ft.lay.addWidget(s.snap)
        s.ik = QCheckBox('Cinemática inversa'); s.ik.setChecked(True); s.ik.setToolTip('Ao arrastar a ponta de um membro, os ossos anteriores acompanham o movimento.'); ft.lay.addWidget(s.ik)
        s.ik_n = QSpinBox(); s.ik_n.setRange(2, 5); s.ik_n.setValue(2); ft.lay.addWidget(s.frow('Ossos afetados', s.ik_n))
        hint = QLabel('Segure Shift ao arrastar para alternar entre cinemática inversa e girar só o osso.'); hint.setObjectName('muted'); hint.setWordWrap(True); ft.lay.addWidget(hint); iv.addWidget(ft)
        cn = Section('Cena')
        for txt, key in (('Cor do fundo', 'bg'), ('Cor do boneco', 'ch')):
            bb = QPushButton(txt); bb.clicked.connect(lambda _=0, k=key: s.pick(k)); cn.lay.addWidget(bb)
        bs = QPushButton(' Cenário'); bs.setIcon(icon('scene')); bs.setMenu(s.scn_menu); cn.lay.addWidget(bs); iv.addWidget(cn)
        qa = Section('Animação rápida'); s.tpl = QComboBox(); s.tpl.addItem('Escolher…', ''); [s.tpl.addItem(a, b) for a, b in (('Andar', 'walk'), ('Acenar', 'wave'), ('Pular', 'jump'))]
        s.tpl.activated.connect(s.apply_tpl); qa.lay.addWidget(s.frow('Modelo do boneco', s.tpl)); iv.addWidget(qa); iv.addStretch(1)
        return w

    def build_timeline(s):
        w = QWidget(); w.setObjectName('panel'); w.setMinimumHeight(110); v = QVBoxLayout(w); v.setContentsMargins(10, 6, 10, 6); v.setSpacing(6)
        hd = QHBoxLayout(); hd.setSpacing(6); v.addLayout(hd); lab = QLabel('TIMELINE'); lab.setObjectName('ph'); hd.addWidget(lab)
        hd.addWidget(s.ibtn('first', 'Ir para o início', s.to_start))
        s.bplay = QPushButton(' Reproduzir'); s.bplay.setObjectName('go'); s.bplay.setIcon(icon('play', '#ffffff')); s.bplay.setIconSize(QSize(18, 18)); s.bplay.setMinimumWidth(122)
        s.bplay.clicked.connect(s.toggle_play); hd.addWidget(s.bplay)
        s.loop = s.ibtn('loop', 'Repetir a animação', None, True); s.loop.setChecked(True); hd.addWidget(s.loop)
        s.sframe = QSpinBox(); s.sframe.setRange(1, 48); s.sframe.setPrefix('Quadro '); s.sframe.valueChanged.connect(lambda v: s.on_scrub(v - 1)); hd.addWidget(s.sframe)
        s.info = QLabel(); s.info.setObjectName('muted'); hd.addWidget(s.info); hd.addStretch(1)
        lf = QLabel('FPS'); lf.setObjectName('muted'); hd.addWidget(lf); s.sfps = QSpinBox(); s.sfps.setRange(4, 30); s.sfps.setValue(12); s.sfps.valueChanged.connect(lambda v: setattr(s, 'fps', v)); hd.addWidget(s.sfps)
        lq = QLabel('Quadros'); lq.setObjectName('muted'); hd.addWidget(lq); s.snf = QSpinBox(); s.snf.setRange(8, 240); s.snf.setValue(48); s.snf.valueChanged.connect(s.set_frames); hd.addWidget(s.snf)
        le = QLabel('Suavização'); le.setObjectName('muted'); hd.addWidget(le); s.ease = QComboBox(); [s.ease.addItem(a, b) for a, b in (('Linear', 'lin'), ('Suave', 'io'), ('Quique', 'bounce'))]
        s.ease.setCurrentIndex(1); s.ease.currentIndexChanged.connect(lambda: s.go(s.frame)); hd.addWidget(s.ease)
        for txt, ic_, fn, nm in ((' Quadro-chave', 'key', s.add_key, 'key'), (' Remover', 'trash', s.del_key, ''), (' Limpar tudo', None, s.new_scene, '')):
            bb = QPushButton(txt); bb.setObjectName(nm); bb.clicked.connect(fn)
            if ic_: bb.setIcon(icon(ic_, UI_ACC if nm else '#c3c8d0'))
            hd.addWidget(bb)
        sc = QScrollArea(); sc.setWidgetResizable(True); s.track = Track(s); sc.setWidget(s.track); v.addWidget(sc, 1)
        return w

    # -- painéis: recolher, redimensionar e restaurar --
    def set_panel(s, name, on):
        sp, i = (s.vsplit, 1) if name == 'tl' else (s.hsplit, 0 if name == 'left' else 2); j = 0 if name == 'tl' else 1
        sz = sp.sizes()
        if on and sz[i] == 0: take = min(s.pw[name], max(0, sz[j] - 120)); sz[j] -= take; sz[i] = take
        elif not on and sz[i] > 0: s.pw[name] = sz[i]; sz[j] += sz[i]; sz[i] = 0
        sp.setSizes(sz); s.sync_panels()

    def sync_panels(s):
        a, b = s.hsplit.sizes(), s.vsplit.sizes()
        for name, v_ in (('left', a[0]), ('right', a[2]), ('tl', b[1])):
            if v_ > 0: s.pw[name] = v_
        for act, btn, on in ((s.act_left, s.btn_left, a[0] > 0), (s.act_right, s.btn_right, a[2] > 0), (s.act_tl, None, b[1] > 0)):
            act.blockSignals(True); act.setChecked(on); act.blockSignals(False)
            if btn: btn.blockSignals(True); btn.setChecked(on); btn.blockSignals(False)

    def default_layout(s):
        """Disposição original: biblioteca à esquerda, propriedades à direita e timeline embaixo."""
        s.pw = {'left': 232, 'right': 290, 'tl': 230}; W_, H_ = max(s.hsplit.width(), 1000), max(s.vsplit.height(), 700)
        s.hsplit.setSizes([232, W_ - 522, 290]); s.vsplit.setSizes([H_ - 230, 230]); s.sync_panels()

    def showEvent(s, e):
        super().showEvent(e)
        if not s._laid: s._laid = True; QTimer.singleShot(0, s.default_layout)

    def zoom_view(s, f):
        if s.vz is None: s.vz = s.stage.fit()
        s.vz = max(.05, min(8.0, s.vz * f)); s.upd_zoomlab(); s.stage.update()
    def upd_zoomlab(s): s.zlab.setText('%d%%' % round((s.vz or s.stage.fit()) / s.stage.fit() * 100))
    def to_start(s): s.stop(); s.go(0)
    def set_play_ui(s, on): s.bplay.setText(' Pausar' if on else ' Reproduzir'); s.bplay.setIcon(icon('pause' if on else 'play', '#ffffff'))
    def on_pos(s, ax, v):
        if s.live(): s.cur[s.sel][ax] = v; s.set_key(s.frame, s.cur); s.stage.update(); s.track.update()

    def filter_lib(s, text=''):
        t = text.lower().strip(); vis = {}
        for name, cell, sec in s.lib_items: ok = t in name; cell.setVisible(ok); vis[id(sec)] = vis.get(id(sec), False) or ok
        for name, cell, sec in s.lib_items: sec.setVisible(vis.get(id(sec), True))

    def slider(s, lo, hi, v, cb):
        w = QSlider(Qt.Orientation.Horizontal); w.setRange(lo, hi); w.setValue(v); w.valueChanged.connect(cb); return w

    def build_menu(s):
        m = s.menuBar().addMenu('Arquivo')
        for txt, fn in (('Novo', s.new_scene), ('Abrir projeto…', s.open_project), ('Salvar projeto…', s.save_project), ('Exportar vídeo MP4…', s.export_mp4),
                         ('Exportar personagem…', s.export_char), ('Importar personagem…', s.import_char)):
            a = QAction(txt, s); a.triggered.connect(lambda _=0, f=fn: f()); m.addAction(a)
        v = s.menuBar().addMenu('Exibir')
        s.act_left, s.act_right, s.act_tl = (QAction(t, s, checkable=True) for t in ('Biblioteca (painel esquerdo)', 'Propriedades (painel direito)', 'Timeline'))
        for act, name in ((s.act_left, 'left'), (s.act_right, 'right'), (s.act_tl, 'tl')): act.triggered.connect(lambda on, n=name: s.set_panel(n, on)); v.addAction(act)
        v.addSeparator(); r = QAction('Restaurar disposição original', s); r.triggered.connect(lambda: s.default_layout()); v.addAction(r)

    def rebuild_lib(s):
        while s.lib.count():
            w = s.lib.takeAt(0).widget()
            if w: w.setParent(None); w.deleteLater()
        s.lib_items = []
        cats = (('Personagens', ['boneco', 'gato'] + ['c%d' % i for i in sorted(CH)]), ('Formas', ['bola', 'caixa', 'estrela', 'coracao', 'balao']), ('Cenário', ['arvore', 'casa', 'sol', 'nuvem']))
        for title, kinds in cats:
            sec = Section(title); g = QGridLayout(); g.setSpacing(6); sec.lay.addLayout(g)
            for i, k in enumerate(kinds):
                cell = QWidget(); cg = QGridLayout(cell); cg.setContentsMargins(0, 0, 0, 0); nm = kind_name(k)
                b = QToolButton(); b.setObjectName('lib'); b.setText({'balao': 'Balão'}.get(k, nm if len(nm) <= 10 else nm[:9] + '…')); b.setIcon(icon('boneco' if is_cu(k) else k))
                b.setIconSize(QSize(26, 26)); b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon); b.setFixedSize(62, 60); b.setToolTip('Adicionar "%s" à cena' % nm)
                b.clicked.connect(lambda _=0, kk=k: s.add_obj(kk)); cg.addWidget(b, 0, 0)
                if is_cu(k):
                    e = QToolButton(); e.setObjectName('mini'); e.setIcon(icon('edit')); e.setIconSize(QSize(12, 12)); e.setFixedSize(20, 20); e.setToolTip('Editar personagem')
                    e.clicked.connect(lambda _=0, kk=k: s.open_editor(int(kk[1:]))); cg.addWidget(e, 0, 0, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight)
                g.addWidget(cell, i // 3, i % 3); s.lib_items.append((nm.lower(), cell, sec))
            s.lib.addWidget(sec)
        s.lib.addStretch(1); s.filter_lib(s.search.text() if hasattr(s, 'search') else '')

    # ---- modelo ----
    def fix(s, p):
        for ob in s.OB:
            if ob['id'] not in p: p[ob['id']] = copy.deepcopy(ob['b'])
        return p

    def vis(s, ob, f=None):
        """O objeto existe neste quadro? (do quadro em que foi adicionado até o quadro em que some)"""
        f = s.frame if f is None else f
        return ob.get('f0', 0) <= f and (ob.get('f1') is None or f <= ob['f1'])

    def pose_at(s, f):
        r = {}; ease = EASE[s.ease.currentData()]
        for ob in s.OB:
            i = ob['id']; f0 = ob.get('f0', 0)
            ks = [k for k in s.K if i in k['p'] and k['t'] >= f0]  # quadros-chave anteriores ao surgimento não valem
            if not ks or ks[0]['t'] > f0: ks.insert(0, {'t': f0, 'p': {i: ob['b']}})  # posição em que o objeto foi colocado
            a = b = None
            for k in ks:
                if k['t'] <= f: a = k
                if k['t'] >= f and b is None: b = k
            if a is None: r[i] = copy.deepcopy(b['p'][i])
            elif b is None or a is b: r[i] = copy.deepcopy(a['p'][i])
            else:
                A, Z = a['p'][i], b['p'][i]; u = ease((f - a['t']) / (b['t'] - a['t']))
                n = {'x': A['x'] + (Z['x'] - A['x']) * u, 'y': A['y'] + (Z['y'] - A['y']) * u, 's': A['s'] + (Z['s'] - A['s']) * u,
                     'r': A['r'] + da(A['r'], Z['r']) * u}
                if 'a' in A and 'a' in Z: n['a'] = {k: A['a'][k] + da(A['a'][k], Z['a'].get(k, A['a'][k])) * u for k in A['a']}
                r[i] = n
        return r

    def set_key(s, t, p):
        e = {'t': t, 'p': copy.deepcopy(s.fix(p))}
        for i, k in enumerate(s.K):
            if k['t'] == t: s.K[i] = e; return
        s.K.append(e); s.K.sort(key=lambda k: k['t'])

    def go(s, f):
        s.frame = max(0, min(s.N - 1, f)); s.cur = s.pose_at(s.frame); s.cam = s.cam_at(s.frame); s.refresh()

    def refresh(s):
        s.busy = True
        s.scrub.setRange(0, s.N - 1); s.scrub.setValue(s.frame); s.czoom.setValue(round(s.cam['z'] * 100))
        s.info.setText('%.2fs / %.2fs   ·   %d quadro(s)-chave' % (s.frame / s.fps, s.N / s.fps, len(s.K))); s.sframe.setMaximum(s.N); s.sframe.setValue(s.frame + 1)
        ob = s.ob_of(s.sel); s.selp.setVisible(bool(ob))
        if ob:
            q = s.cur.get(ob['id'], ob['b']); s.sn.setText('<b>%s</b>' % kind_name(ob['k']))
            s.sz.setValue(round(q['s'] * 100)); s.rt.setValue(round(rd(q['r'])))
            s.sp0.setMaximum(s.N); s.sp1.setMaximum(s.N); s.sp0.setValue(ob.get('f0', 0) + 1); s.sp1.setValue(0 if ob.get('f1') is None else ob['f1'] + 1)
            s.tx.setVisible(ob['k'] == 'balao'); s.tx.setText(ob.get('t', '')); s.bed.setVisible(is_cu(ob['k'])); s.det.setVisible(ob['k'] == 'balao' or is_cu(ob['k']))
            s.px.setValue(q['x']); s.py.setValue(q['y'])
        s.nosel.setVisible(not ob); s.busy = False; s.track.sync(); s.track.update(); s.stage.update(); s.upd_zoomlab()

    def ob_of(s, i): return next((o for o in s.OB if o['id'] == i), None)

    def new_scene(s):
        s.stop(); s.OB, s.K, s.cur, s.sel, s.frame = [], [], {}, None, 0
        s.CK, s.cam, s.scn = [], {'x': 320.0, 'y': 200.0, 'z': 1.0}, {'tipo': 'liso', 'img': None, 'sz': 1280}
        s.add_obj('boneco'); s.go(0)

    def add_obj(s, k):
        s.stop(); n = len(s.OB); cxv = s.cam['x'] if s.thru else s.vx; b = {'x': cxv + ((n % 5) - 2) * 70, 'y': PROP_Y.get(k, 350 - kind_h(k)), 's': 1.0, 'r': 0.0}
        if is_sk(k): b['a'] = def_a(k)
        ob = {'id': s.uid, 'k': k, 't': 'Oi!', 'b': b, 'f0': s.frame, 'f1': None}; s.uid += 1
        if k == 'boneco' and not n: b['x'] = 320
        s.snap_p(ob, b); s.OB.append(ob)
        s.fix(s.cur); s.sel = ob['id']; s.refresh()

    def snap_p(s, ob, q):
        if not s.snap.isChecked(): return
        q['x'] = round(q['x'] / 40) * 40; y = round(q['y'] / 40) * 40; h = kind_h(ob['k'])
        if h:
            g = 350 - h * q['s']
            if abs(q['y'] - g) < abs(q['y'] - y): y = g
        q['y'] = y

    # ---- câmera da animação ----
    def cam_at(s, f):
        K = s.CK
        if not K: return {'x': 320.0, 'y': 200.0, 'z': 1.0}
        a = b = None
        for k in K:
            if k['t'] <= f: a = k
            if k['t'] >= f and b is None: b = k
        if a is None: return {x: b[x] for x in 'xyz'}
        if b is None or a is b: return {x: a[x] for x in 'xyz'}
        u = EASE[s.ease.currentData()]((f - a['t']) / (b['t'] - a['t']))
        return {'x': a['x'] + (b['x'] - a['x']) * u, 'y': a['y'] + (b['y'] - a['y']) * u, 'z': math.exp(math.log(a['z']) + (math.log(b['z']) - math.log(a['z'])) * u)}

    def cam_rect(s, c=None):
        c = c or s.cam; return (c['x'] - 320 / c['z'], c['y'] - 200 / c['z'], c['x'] + 320 / c['z'], c['y'] + 200 / c['z'])

    def set_cam_key(s, t, c):
        e = {'t': t, 'x': c['x'], 'y': c['y'], 'z': c['z']}
        for i, k in enumerate(s.CK):
            if k['t'] == t: s.CK[i] = e; return
        s.CK.append(e); s.CK.sort(key=lambda k: k['t'])

    def cam_commit(s): s.set_cam_key(s.frame, s.cam); s.refresh()
    def cam_zoom(s, f): s.cam['z'] = max(.2, min(4.0, s.cam['z'] * f)); s.cam_commit()
    def on_czoom(s, v):
        if not s.busy: s.cam['z'] = v / 100; s.cam_commit()
    def cam_key_here(s): s.cam_commit()
    def cam_key_del(s): s.CK = [k for k in s.CK if k['t'] != s.frame]; s.go(s.frame)
    def set_cam_mode(s, on):
        s.cam_mode = on
        if on and s.thru: s.bthru.setChecked(False)
        s.stage.update()
    def set_thru(s, on):
        s.thru = on
        if on and s.cam_mode: s.bcam.setChecked(False)
        s.stage.update()
    def center_view(s): s.vx, s.vy, s.vz = 320.0, 200.0, None; s.upd_zoomlab(); s.stage.update()

    # ---- cenários ----
    def set_scn(s, t): s.scn['tipo'] = t; s.stage.update()
    def scn_image(s, path=None):
        path = path or QFileDialog.getOpenFileName(s, 'Imagem do cenário', '', 'Imagens (*.png *.jpg *.jpeg *.bmp *.webp)')[0]
        if not path: return
        im = QImage(path)
        if im.isNull(): QMessageBox.warning(s, 'Cenário', 'Não foi possível abrir essa imagem.'); return
        if im.width() > 2048: im = im.scaledToWidth(2048, Qt.TransformationMode.SmoothTransformation)
        s.scn.update(tipo='imagem', img=to_b64(im)); s.stage.update()
    def scn_width(s, v=None):
        if v is None: v, ok = QInputDialog.getInt(s, 'Cenário', 'Largura da imagem (unidades do palco):', int(s.scn.get('sz', 1280)), 100, 20000)
        else: ok = True
        if ok: s.scn['sz'] = v; s.stage.update()

    def draw_scenario(s, p, v):
        x0, y0, x1, y1 = v; t = s.scn['tipo']; w = x1 - x0; G = 350
        if t in ('liso', 'imagem'):
            p.fillRect(QRectF(x0 - 2, y0 - 2, w + 4, y1 - y0 + 4), QColor(s.bg))
            if t == 'imagem' and s.scn.get('img'):
                im = qimg(s.scn['img'])
                if not im.isNull():
                    ww = s.scn.get('sz', 1280); hh = ww * im.height() / im.width(); tr = p.worldTransform()
                    p.drawImage(QRectF(320 - ww / 2, 200 - hh / 2, ww, hh), mip(s.scn['img'], ww * math.hypot(tr.m11(), tr.m12())))
            return
        c = {'campo': ('#7ec8f0', '#e6f6ff', '#7bc67b'), 'noite': ('#0a0f26', '#2e3b6e', '#1d2742'),
             'deserto': ('#f7b267', '#ffe7bd', '#e0b066'), 'cidade': ('#aebccd', '#eef2f7', '#484d58')}[t]
        gr = QLinearGradient(0, G - 700, 0, G); gr.setColorAt(0, QColor(c[0])); gr.setColorAt(1, QColor(c[1]))
        p.fillRect(QRectF(x0 - 2, y0 - 2, w + 4, G - y0 + 2), QBrush(gr))
        fl = lambda a, b: range(math.floor(a) - 1, math.floor(b) + 2)
        if t == 'campo':
            for i in fl(x0 / 760, x1 / 760):
                st(p, '#ffffff', None); cx_, cy_ = i * 760 + rnd(i) * 300, 40 + rnd(i + 5) * 90
                for dx, dy, rx in ((-40, 6, 38), (0, -8, 50), (44, 6, 36)): p.drawEllipse(QPointF(cx_ + dx, cy_ + dy), rx, 24)
            for i in fl(x0 / 2400, x1 / 2400): st(p, '#ffd23f', None); circ(p, i * 2400 + 300, 80, 34)
            for i in fl(x0 / 520, x1 / 520):
                st(p, '#6ab36a', None); p.drawEllipse(QPointF(i * 520 + rnd(i) * 120, G), 190 + rnd(i + 99) * 90, 55 + rnd(i + 7) * 50)
        elif t == 'noite':
            for ix in fl(x0 / 240, x1 / 240):
                for iy in fl(y0 / 240, G / 240):
                    for k in range(4):
                        sx, sy = ix * 240 + rnd(ix * 1009 + iy * 31 + k) * 240, iy * 240 + rnd(ix * 77 + iy * 1013 + k + 50) * 240
                        if sy < G - 5: st(p, '#ffffff', None); circ(p, sx, sy, 1.5)
            for i in fl(x0 / 1700, x1 / 1700): st(p, '#f5f3e7', None); circ(p, i * 1700 + 250, 70, 30); st(p, '#2e3b6e', None); circ(p, i * 1700 + 266, 62, 26)
        elif t == 'deserto':
            for i in fl(x0 / 2000, x1 / 2000): st(p, '#fff1c1', None); circ(p, i * 2000 + 420, 90, 46)
            for i in fl(x0 / 480, x1 / 480): st(p, '#d99b4f', None); p.drawEllipse(QPointF(i * 480 + rnd(i) * 140, G), 210 + rnd(i + 3) * 80, 40 + rnd(i + 8) * 45)
        elif t == 'cidade':
            for layer, (pitch, col, hmin, hmax) in enumerate(((170, '#b7c3d4', 150, 280), (120, '#8f9db3', 90, 260))):
                for i in fl(x0 / pitch, x1 / pitch):
                    bw, bh = 70 + rnd(i * 3 + layer) * 45, hmin + rnd(i * 5 + layer + 11) * (hmax - hmin); bx = i * pitch
                    st(p, col, None); p.drawRect(QRectF(bx, G - bh, bw, bh))
                    if layer:
                        for wy in range(int(G - bh + 12), G - 12, 22):
                            for wx in range(int(bx + 8), int(bx + bw - 12), 18): st(p, '#ffe08a' if rnd(wx * 7 + wy) > .6 else '#dfe7f2', None); p.drawRect(QRectF(wx, wy, 9, 12))
        p.fillRect(QRectF(x0 - 2, G, w + 4, y1 - G + 2), QColor(c[2]))
        if t == 'cidade':
            st(p, '#e8e8e8', None); i = math.floor(x0 / 80) * 80
            while i < x1: p.drawRect(QRectF(i, G + 36, 40, 4)); i += 80

    def label(s, p, x, y, text, u):
        f = QFont(); f.setPixelSize(12); f.setBold(True); w = QFontMetrics(f).horizontalAdvance(text) + 12
        p.save(); p.translate(x, y); p.scale(u, u); p.setFont(f); st(p, '#ffffff', INK, 1.5); p.drawRoundedRect(QRectF(0, 0, w, 20), 5, 5)
        p.setPen(QColor(INK)); p.drawText(QRectF(0, 0, w, 20), Qt.AlignmentFlag.AlignCenter, text); p.restore()

    def paint_scene(s, p, cur, handles, sel, drag, frame=None, view=None, gizmo=False):
        fr = s.frame if frame is None else frame; u = s.pxu if (handles or gizmo) else 1.0
        x0, y0, x1, y1 = view or s.cam_rect()
        s.draw_scenario(p, (x0, y0, x1, y1))
        if s.grid_on:
            sp = 40
            while (x1 - x0) / sp > 70 or (y1 - y0) / sp > 70: sp *= 2
            pen = QPen(QColor(120, 140, 170, 46), 1); pen.setCosmetic(True); p.setPen(pen)
            i = math.floor(x0 / sp) * sp
            while i <= x1: p.drawLine(QPointF(i, y0), QPointF(i, y1)); i += sp
            j = math.floor(y0 / sp) * sp
            while j <= y1: p.drawLine(QPointF(x0, j), QPointF(x1, j)); j += sp
        if drag and not drag['bone'] and s.snap.isChecked() and (x1 - x0) / 40 < 60 and (y1 - y0) / 40 < 60:
            st(p, '#ff5d3a', None)
            for i in range(math.floor(x0 / 40), math.floor(x1 / 40) + 2):
                for j in range(math.floor(y0 / 40), math.floor(y1 / 40) + 2): circ(p, i * 40, j * 40, 2.5 * u)
        if s.scn['tipo'] == 'liso': p.setPen(QPen(QColor('#2a9d8f'), 4)); p.drawLine(QPointF(x0, 350), QPointF(x1, 350))
        for bk in (True, False):
            for ob in s.OB:
                if (ob['k'] in BK) != bk or ob['id'] not in cur or not s.vis(ob, fr): continue
                q = cur[ob['id']]; p.save(); p.translate(q['x'], q['y']); p.rotate(rd(q['r'])); p.scale(q['s'], q['s'])
                st(p); draw_kind(p, s, ob, q); p.restore()
                if handles and sel == ob['id']:
                    p.setPen(QPen(QColor('#ff5d3a'), 2.5 * u, Qt.PenStyle.DashLine)); p.setBrush(Qt.BrushStyle.NoBrush); circ(p, q['x'], q['y'], 32 * q['s'] + 4 * u)
        if handles:
            for ob in s.OB:
                if not is_sk(ob['k']) or ob['id'] not in cur or not s.vis(ob, fr): continue
                q = cur[ob['id']]; o = fk(q, bones_of(ob['k']))
                for b in bones_of(ob['k']):
                    if len(b) > 4 and b[4]: continue  # partes intocáveis não mostram a bolinha
                    n = b[0]; x, y = W(q, o[n]['x1'], o[n]['y1']); st(p, '#ff5d3a', '#ffffff', 2.5 * u); circ(p, x, y, 8 * u)
                st(p, '#ffb703', INK, 2.5 * u); circ(p, q['x'], q['y'], 9 * u)
            hv = drag if drag and drag.get('bone') else s.hover
            ob = s.ob_of(hv['id']) if hv else None
            if ob and ob['id'] in cur and hv.get('bone'):
                q = cur[ob['id']]; o = fk(q, bones_of(ob['k'])); x, y = W(q, o[hv['bone']]['x1'], o[hv['bone']]['y1'])
                st(p, None, '#ffffff', 4 * u); circ(p, x, y, 12 * u); st(p, None, INK, 2 * u); circ(p, x, y, 12 * u)
                s.label(p, x + 14 * u, y - 30 * u, s.bone_name(ob, hv['bone']), u)
            if drag and drag.get('tgt'):
                p.setPen(QPen(QColor('#2a9d8f'), 2.5 * u, Qt.PenStyle.DashLine)); p.setBrush(Qt.BrushStyle.NoBrush); circ(p, *drag['tgt'], 13 * u)
        if gizmo:  # moldura da câmera da animação
            cx0, cy0, cx1, cy1 = s.cam_rect(); on = s.cam_mode
            p.setPen(QPen(QColor('#ff5d3a' if on else '#5c6b85'), (3 if on else 2) * u, Qt.PenStyle.SolidLine if on else Qt.PenStyle.DashLine)); p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(QRectF(cx0, cy0, cx1 - cx0, cy1 - cy0))
            s.label(p, cx0 + 6 * u, cy0 + 6 * u, '🎥 Câmera da animação' + (' (arraste para mover, roda = zoom)' if on else ''), u)
            if on: cxm, cym = (cx0 + cx1) / 2, (cy0 + cy1) / 2; p.drawLine(QPointF(cxm - 12 * u, cym), QPointF(cxm + 12 * u, cym)); p.drawLine(QPointF(cxm, cym - 12 * u), QPointF(cxm, cym + 12 * u))

    # ---- mouse na cena ----
    def nearest_handle(s, x, y, r=None):
        """Articulação mais próxima do mouse (a do objeto selecionado tem pequena preferência)."""
        r = 18 * s.pxu if r is None else r; best, bd = None, r
        for ob in s.OB:
            if not is_sk(ob['k']) or ob['id'] not in s.cur or not s.vis(ob): continue
            q = s.cur[ob['id']]; bs = bones_of(ob['k']); o = fk(q, bs)
            for b in bs:
                if len(b) > 4 and b[4]: continue  # intocável: não pode ser pega
                n = b[0]; wx, wy = W(q, o[n]['x1'], o[n]['y1']); d = math.hypot(x - wx, y - wy) - (4 if ob['id'] == s.sel else 0)
                if d <= bd: bd, best = d, {'id': ob['id'], 'bone': n}
        return best

    def bone_name(s, ob, bone):
        if is_cu(ob['k']):
            p = next((x for x in CH[int(ob['k'][1:])]['parts'] if x['id'] == bone), None)
            if p: return p.get('n') or bone
        return LB.get(bone, bone)

    def on_press(s, x, y):
        hit = s.nearest_handle(x, y)
        if not hit:
            for ob in reversed(s.OB):
                q = s.cur.get(ob['id'])
                if q and s.vis(ob) and math.hypot(x - q['x'], y - q['y']) < (20 if is_sk(ob['k']) else 30) * max(.7, q['s']):
                    hit = {'id': ob['id'], 'bone': None, 'off': (q['x'] - x, q['y'] - y)}; break
        s.sel = hit['id'] if hit else None; s.hover = hit if hit and hit['bone'] else None; s.refresh(); return hit

    def on_move(s, d, x, y, shift=False):
        ob = s.ob_of(d['id']); q = s.cur.get(d['id'])
        if not ob or not q: return
        if d['bone']:
            bs = bones_of(ob['k']); o = fk(q, bs); par = next(b[1] for b in bs if b[0] == d['bone'])
            c, sn = math.cos(q['r']), math.sin(q['r']); dx, dy = (x - q['x']) / q['s'], (y - q['y']) / q['s']
            lx, ly = dx * c + dy * sn, -dx * sn + dy * c; e = o[d['bone']]
            if s.ik.isChecked() != shift:
                ch = chain_of(bs, d['bone'], s.ik_n.value())
                if len(ch) > 1: solve_ik(q, bs, ch, lx, ly); d['tgt'] = (x, y); return
            d.pop('tgt', None)
            q['a'][d['bone']] = math.atan2(lx - e['x0'], ly - e['y0']) - o[par]['abs']
        else:
            q['x'], q['y'] = x + d['off'][0], y + d['off'][1]; s.snap_p(ob, q)   # o mundo não tem limites

    def on_release(s): s.set_key(s.frame, s.cur); s.refresh()

    # ---- painel do objeto ----
    def live(s): return not s.busy and not s.playing and s.sel in s.cur
    def on_size(s, v):
        if s.live(): s.cur[s.sel]['s'] = v / 100; s.set_key(s.frame, s.cur); s.stage.update(); s.track.update()
    def on_rot(s, v):
        if s.live(): s.cur[s.sel]['r'] = math.radians(v); s.set_key(s.frame, s.cur); s.stage.update(); s.track.update()
    def on_text(s, t):
        ob = s.ob_of(s.sel)
        if ob and not s.busy: ob['t'] = t; s.stage.update()
    def on_life(s, _=None):
        ob = s.ob_of(s.sel)
        if not ob or s.busy: return
        f0 = s.sp0.value() - 1; v = s.sp1.value(); f1 = None if v == 0 else max(v - 1, f0)
        ob['f0'], ob['f1'] = f0, f1; s.go(s.frame)

    def life_here(s, start):
        ob = s.ob_of(s.sel)
        if not ob: return
        if start:
            ob['f0'] = s.frame
            if ob.get('f1') is not None and ob['f1'] < s.frame: ob['f1'] = None
        elif s.frame - 1 < ob.get('f0', 0): s.del_sel(); return   # nunca chegaria a aparecer
        else: ob['f1'] = s.frame - 1
        s.go(s.frame)

    def ask_remove(s):
        """Pergunta se o objeto sai da cena desde o início ou só a partir do quadro atual."""
        ob = s.ob_of(s.sel)
        if not ob: return
        box = QMessageBox(s); box.setWindowTitle('Remover da cena'); box.setIcon(QMessageBox.Icon.Question)
        box.setText('Remover "%s" a partir de quando?' % kind_name(ob['k']))
        box.setInformativeText('Desde o início: o objeto some de todos os quadros.\n'
                               'Só a partir deste quadro: ele continua existindo nos quadros anteriores.')
        b0 = box.addButton('Desde o início', QMessageBox.ButtonRole.DestructiveRole)
        b1 = box.addButton('Só a partir deste quadro (%d)' % (s.frame + 1), QMessageBox.ButtonRole.AcceptRole)
        bc = box.addButton('Cancelar', QMessageBox.ButtonRole.RejectRole); box.setEscapeButton(bc)
        if s.frame <= ob.get('f0', 0): b1.setEnabled(False); b1.setToolTip('O objeto ainda não existia antes deste quadro.')
        box.exec(); c = box.clickedButton()
        if c is b0: s.del_sel()
        elif c is b1: s.life_here(False)

    def del_sel(s):
        i = s.sel
        if i is None: return
        s.OB = [o for o in s.OB if o['id'] != i]
        for k in s.K: k['p'].pop(i, None)
        s.cur.pop(i, None); s.sel = None; s.refresh()
    def edit_sel(s):
        ob = s.ob_of(s.sel)
        if ob and is_cu(ob['k']): s.open_editor(int(ob['k'][1:]))

    # ---- linha do tempo e reprodução ----
    def on_scrub(s, v):
        if not s.busy: s.stop(); s.go(v)
    def add_key(s): s.set_key(s.frame, s.cur); s.refresh()
    def del_key(s): s.K = [k for k in s.K if k['t'] != s.frame]; s.go(s.frame)
    def set_frames(s, v):
        r = v / s.N; s.N = v
        for k in s.K + s.CK: k['t'] = min(v - 1, round(k['t'] * r))
        s.go(min(s.frame, v - 1))
    def pick(s, key):
        c = QColorDialog.getColor(QColor(getattr(s, key)), s, 'Escolher cor')
        if c.isValid(): setattr(s, key, c.name()); s.stage.update()
    def toggle_play(s): s.stop() if s.playing else s.play()
    def play(s):
        if not s.K and not s.CK: return
        s.playing = True; s.set_play_ui(True); s.frame = 0; s.cur = s.pose_at(0); s.cam = s.cam_at(0); s.t0 = time.perf_counter(); s.timer.start(16)
    def stop(s):
        s.playing = False; s.timer.stop(); s.set_play_ui(False); s.stage.update()
    def tick(s):
        f = int((time.perf_counter() - s.t0) * s.fps)
        if f >= s.N:
            if s.loop.isChecked(): s.t0 = time.perf_counter(); f = 0
            else: s.stop(); s.go(s.N - 1); return
        s.frame = f; s.cur = s.pose_at(f); s.cam = s.cam_at(f); s.busy = True; s.scrub.setValue(f); s.busy = False
        s.info.setText('%.2fs / %.2fs' % (f / s.fps, s.N / s.fps)); s.sframe.blockSignals(True); s.sframe.setValue(f + 1); s.sframe.blockSignals(False); s.stage.update(); s.track.update()

    def apply_tpl(s, _):
        v = s.tpl.currentData(); s.tpl.setCurrentIndex(0)
        if not v: return
        s.stop(); tg = s.ob_of(s.sel) if (s.ob_of(s.sel) or {}).get('k') == 'boneco' else next((o for o in s.OB if o['k'] == 'boneco'), None)
        if not tg: QMessageBox.information(s, 'Modelo', 'Coloque um boneco na cena para usar os modelos.'); return
        base = copy.deepcopy(s.cur); y0 = base[tg['id']]['y']; s.K = []
        for i in range(5):
            p = copy.deepcopy(base); q = p[tg['id']]; a = q['a'] = def_a('boneco'); ph = i / 4 * 2 * PI
            t = round(i / 4 * (s.N - 1)); sn, c = math.sin(ph), math.cos(ph)
            if v == 'walk':
                q['x'] = 90 + i / 4 * 460; a.update(ll1=.15 + .7 * sn, rl1=-.15 - .7 * sn, ll2=-.1 - .6 * max(0, c), rl2=-.1 - .6 * max(0, -c),
                                                   la1=PI - .4 - .6 * sn, ra1=PI + .4 - .6 * sn, la2=.3, ra2=-.3)
            if v == 'wave': a.update(ra1=PI + 2.6, ra2=.7 * sn, head=.12 * sn)
            if v == 'jump':
                up = (1 if i == 1 else .6) if i in (1, 3) else 0; q['y'] = y0 - up * 90
                a.update(ll1=.15 + (-.2 if up else .3), ll2=-.5 if up else -.9, rl1=-.15 + (.2 if up else -.3), rl2=.5 if up else .9,
                         la1=PI - .4 - up * 1.8, ra1=PI + .4 + up * 1.8)
            s.set_key(t, p)
        s.go(0)

    # ---- arquivos ----
    def project_dict(s):
        used = {int(o['k'][1:]) for o in s.OB if is_cu(o['k'])}
        return {'v': 1, 'N': s.N, 'fps': s.fps, 'bg': s.bg, 'ch': s.ch, 'uid': s.uid, 'objs': s.OB,
                'cam': s.CK, 'scn': s.scn, 'grid': s.grid_on,
                'keys': [{'t': k['t'], 'p': {str(i): q for i, q in k['p'].items()}} for k in s.K], 'chars': [CH[i] for i in used if i in CH]}

    def save_project(s, path=None):
        path = path or QFileDialog.getSaveFileName(s, 'Salvar projeto', 'animacao.mexe', 'Projeto Mexe-Boneco (*.mexe)')[0]
        if path:
            with open(path, 'w', encoding='utf-8') as f: json.dump(s.project_dict(), f)

    def open_project(s, path=None):
        path = path or QFileDialog.getOpenFileName(s, 'Abrir projeto', '', 'Projeto Mexe-Boneco (*.mexe)')[0]
        if not path: return
        with open(path, encoding='utf-8') as f: d = json.load(f)
        s.stop()
        idmap = {}
        for c in d.get('chars', []):  # personagens do projeto: reaproveita iguais e renumera os que conflitam
            try: cc = clean_char({'formato': 'mexe-personagem', 'name': c.get('name'), 'parts': c.get('parts')})
            except ValueError: continue
            same = next((i for i, v in CH.items() if char_norm(v) == json.dumps(cc, sort_keys=True)), None)
            if same is None: same = max(CH, default=0) + 1; CH[same] = {'id': same, 'name': cc['name'], 'parts': cc['parts']}
            idmap[c['id']] = same
        for o in d['objs']:
            if is_cu(o['k']): o['k'] = 'c%d' % idmap.get(int(o['k'][1:]), -1)
        d['objs'] = [o for o in d['objs'] if not is_cu(o['k']) or int(o['k'][1:]) in CH]
        save_chars(); s.rebuild_lib()
        s.N, s.fps, s.bg, s.ch, s.uid, s.OB = d['N'], d['fps'], d['bg'], d['ch'], d['uid'], d['objs']
        ids = {o['id'] for o in s.OB}
        s.K = [{'t': k['t'], 'p': {int(i): q for i, q in k['p'].items() if int(i) in ids}} for k in d['keys']]
        s.snf.blockSignals(True); s.snf.setValue(s.N); s.snf.blockSignals(False); s.sfps.setValue(s.fps)
        s.CK = [{'t': int(k['t']), 'x': float(k['x']), 'y': float(k['y']), 'z': max(.2, min(4.0, float(k['z'])))} for k in d.get('cam', []) if isinstance(k, dict)]
        s.scn = d.get('scn') or {'tipo': 'liso', 'img': None, 'sz': 1280}; s.grid_on = bool(d.get('grid', True)); s.chk_grid.setChecked(s.grid_on)
        s.sel = None; s.go(0)

    def export_mp4(s, path=None, width=1280):
        if not s.K and not s.CK: QMessageBox.information(s, 'Exportar', 'Crie uma animação antes de exportar.'); return False
        path = path or QFileDialog.getSaveFileName(s, 'Exportar vídeo', 'animacao.mp4', 'Vídeo MP4 (*.mp4)')[0]
        if not path: return False
        try:
            import imageio_ffmpeg; exe = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception: exe = 'ffmpeg'
        Wd, Ht = width, width * 400 // 640
        cmd = [exe, '-y', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', '%dx%d' % (Wd, Ht), '-r', str(s.fps), '-i', '-', '-an',
               '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', path]
        try:
            pr = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                  creationflags=0x08000000 if os.name == 'nt' else 0)
        except OSError as ex:
            QMessageBox.warning(s, 'Exportar', 'Não foi possível iniciar o conversor de vídeo:\n%s' % ex); return False
        for f in range(s.N):
            im = QImage(Wd, Ht, QImage.Format.Format_RGBA8888_Premultiplied); p = QPainter(im)
            c = s.cam_at(f); p.setRenderHints(RH.Antialiasing | RH.SmoothPixmapTransform); p.scale(Wd / 640, Wd / 640)
            p.translate(320, 200); p.scale(c['z'], c['z']); p.translate(-c['x'], -c['y'])   # o vídeo mostra o que a câmera enquadra
            s.paint_scene(p, s.pose_at(f), False, None, None, f, s.cam_rect(c)); p.end(); pr.stdin.write(bytes(im.constBits()))
        pr.stdin.close(); ok = pr.wait() == 0
        if not ok: QMessageBox.warning(s, 'Exportar', 'O conversor de vídeo falhou.')
        return ok

    def export_char(s, cid=None, path=None):
        if not CH: QMessageBox.information(s, 'Exportar personagem', 'Você ainda não criou nenhum personagem.'); return False
        ob = s.ob_of(s.sel)
        if cid is None and ob and is_cu(ob['k']): cid = int(ob['k'][1:])
        if cid is None:
            from PySide6.QtWidgets import QInputDialog
            names = ['%s (%d)' % (CH[i]['name'], i) for i in sorted(CH)]
            pick, ok = QInputDialog.getItem(s, 'Exportar personagem', 'Qual personagem?', names, 0, False)
            if not ok: return False
            cid = sorted(CH)[names.index(pick)]
        c = CH[cid]
        path = path or QFileDialog.getSaveFileName(s, 'Exportar personagem', c['name'] + '.mexepers', 'Personagem Mexe-Boneco (*.mexepers)')[0]
        if not path: return False
        with open(path, 'w', encoding='utf-8') as f: f.write(char_json(c))
        return True

    def import_char(s, path=None):
        path = path or QFileDialog.getOpenFileName(s, 'Importar personagem', '', 'Personagem Mexe-Boneco (*.mexepers)')[0]
        if not path: return None
        try:
            if os.path.getsize(path) > 60_000_000: raise ValueError('O arquivo é grande demais.')
            with open(path, encoding='utf-8') as f: c = clean_char(json.load(f))
        except (OSError, ValueError) as ex:
            QMessageBox.warning(s, 'Importar personagem', 'Não foi possível importar:\n%s' % ex); return None
        cid = max(CH, default=0) + 1; CH[cid] = {'id': cid, 'name': c['name'], 'parts': c['parts']}
        save_chars(); s.rebuild_lib(); s.add_obj('c%d' % cid); return cid

    def open_editor(s, cid):
        CharEditor(s, cid).exec()

    def after_char(s, cid, oldM, new):
        """Aplica o personagem salvo à cena (novo ou editado)."""
        save_chars(); s.rebuild_lib(); k = 'c%d' % cid
        if new: s.add_obj(k); return
        parts = CH[cid]['parts']
        def m(q):
            if not q: return
            q['a'] = {x['id']: (q['a'][x['id']] + x['ang'] - oldM[x['id']]) if x['id'] in q.get('a', {}) and x['id'] in oldM else x['ang'] for x in parts}
        for ob in s.OB:
            if ob['k'] == k:
                m(ob['b'])
                for pose in [s.cur] + [kk['p'] for kk in s.K]: m(pose.get(ob['id']))
        s.refresh()

    def drop_char(s, cid):
        k = 'c%d' % cid; ids = [o['id'] for o in s.OB if o['k'] == k]
        s.OB = [o for o in s.OB if o['k'] != k]
        for kk in s.K:
            for i in ids: kk['p'].pop(i, None)
        for i in ids: s.cur.pop(i, None)
        if s.sel in ids: s.sel = None
        CH.pop(cid, None); save_chars(); s.rebuild_lib(); s.refresh()


# ---------------- construtor de personagem ----------------
def tmpl(t):
    def mk(b, i, **o):
        d = dict(id=b[0], n=LB.get(b[0], b[0]), p=b[1], len=b[2], ang=b[3], w=9, c='#2a9d8f', sh='linha', rad=18, face=0, z=i)
        d.update(o); return d
    if t == 'vazio':
        return [dict(id='p1', n='Osso 1', p='r', len=60, ang=PI, w=12, c='#2a9d8f', sh='linha', rad=18, face=0, z=0)]
    if t == 'quad':
        out = []
        for i, b in enumerate(SK['gato']):
            far = b[0][:2] in ('fr', 'hr'); n = b[0]
            o = dict(c='#c06a22' if far else '#e9893a', w=26 if n == 'body' else 15 if n == 'neck' else 8, z=-10 + i if far else i)
            if n == 'head': o.update(sh='circulo', rad=14, face=2)
            out.append(mk(b, i, **o))
        return out
    return [mk(b, i, **(dict(sh='circulo', rad=19, c='#ffd6a5', w=8, face=1) if b[0] == 'head' else {})) for i, b in enumerate(SK['boneco'])]


class EdCanvas(QWidget):
    """Área de montagem: arraste uma bolinha para mover a parte, arraste o fundo para mover a câmera, roda do mouse dá zoom."""
    def __init__(s, ed):
        super().__init__(); s.ed = ed; s.setMinimumSize(460, 400); s.setMouseTracking(True)
        s.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding); s.mode = None; s.last = None; s.hover = None
    def hit(s, x, y, r=16):
        ed = s.ed; q = ed.q(); o = fk(q, ed.bones()); best, bd = None, r
        for part in ed.parts:
            wx, wy = W(q, o[part['id']]['x1'], o[part['id']]['y1']); d = math.hypot(x - wx, y - wy) - (3 if part['id'] == ed.ksel else 0)
            if d <= bd: bd, best = d, part['id']
        return best
    def paintEvent(s, e):
        ed = s.ed; p = QPainter(s); p.setRenderHints(RH.Antialiasing | RH.SmoothPixmapTransform); p.fillRect(s.rect(), QColor('white'))
        g = 40 * ed.zoom; p.setPen(QPen(QColor(120, 140, 170, 50), 1)); x = ed.kx % g
        while x < s.width(): p.drawLine(int(x), 0, int(x), s.height()); x += g
        y = ed.ky % g
        while y < s.height(): p.drawLine(0, int(y), s.width(), int(y)); y += g
        q = ed.q(); p.save(); p.translate(ed.kx, ed.ky); p.scale(ed.zoom, ed.zoom); draw_parts(p, ed.parts, q); p.restore()
        o = fk(q, ed.bones())
        for x_ in ed.parts:
            wx, wy = W(q, o[x_['id']]['x1'], o[x_['id']]['y1']); on = x_['id'] == ed.ksel
            st(p, '#ffb703' if on else ('#8d99ae' if x_.get('lock') else '#ff5d3a'), INK if on else '#ffffff', 2.5); circ(p, wx, wy, 9 if on else 7)
        st(p, INK, None); circ(p, ed.kx, ed.ky, 6)
        hv = s.mode if s.mode not in (None, 'pan') else s.hover
        part = ed.part(hv) if hv else None
        if part:
            wx, wy = W(q, o[part['id']]['x1'], o[part['id']]['y1']); st(p, None, '#ffffff', 4); circ(p, wx, wy, 12); st(p, None, INK, 2); circ(p, wx, wy, 12)
            f = QFont(); f.setPixelSize(12); f.setBold(True); p.setFont(f); nm = part.get('n') or part['id']; w = QFontMetrics(f).horizontalAdvance(nm) + 12
            bx = min(max(2, wx + 14), s.width() - w - 2); by = max(2, wy - 30)
            st(p, '#ffffff', INK, 1.5); p.drawRoundedRect(QRectF(bx, by, w, 20), 5, 5); p.setPen(QColor(INK)); p.drawText(QRectF(bx, by, w, 20), Qt.AlignmentFlag.AlignCenter, nm)
    def mousePressEvent(s, e):
        ed = s.ed; x, y = e.position().x(), e.position().y(); s.last = (x, y); s.mode = 'pan'
        if e.button() == Qt.MouseButton.LeftButton:
            pid = s.hit(x, y)
            if pid: ed.select(pid); s.mode = pid
        s.update()
    def mouseMoveEvent(s, e):
        ed = s.ed; x, y = e.position().x(), e.position().y()
        if s.mode is None:
            h = s.hit(x, y)
            if h != s.hover: s.hover = h; s.update()
            return
        if s.mode == 'pan': ed.kx += x - s.last[0]; ed.ky += y - s.last[1]
        else: ed.move_part(s.mode, (x - ed.kx) / ed.zoom, (y - ed.ky) / ed.zoom, bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier))
        s.last = (x, y); s.update()
    def mouseReleaseEvent(s, e): s.mode = None; s.update()
    def wheelEvent(s, e):
        ed = s.ed; f = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15; mp = e.position(); ed.zoom_at(mp.x(), mp.y(), f)


class PadCanvas(QWidget):
    def __init__(s, pad): super().__init__(); s.pad = pad; s.setFixedSize(320, 320); s.last = None
    def paintEvent(s, e):
        p = QPainter(s); p.setRenderHints(RH.SmoothPixmapTransform)
        for i in range(16):
            for j in range(16): p.fillRect(i * 20, j * 20, 20, 20, QColor('#e8edf3' if (i + j) % 2 else '#ffffff'))
        p.drawImage(QRectF(0, 0, 320, 320), s.pad.img)
    def seg(s, a, b):
        pad = s.pad; p = QPainter(pad.img); p.setRenderHint(RH.Antialiasing)
        if pad.eraser: p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
        p.setPen(QPen(QColor(pad.color), pad.size.value() * 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawLine(a, b); p.end()
        r = QRectF(a, b).normalized().adjusted(-pad.size.value(), -pad.size.value(), pad.size.value(), pad.size.value())
        pad.bb = r if pad.bb is None else pad.bb.united(r); s.update()
    def mousePressEvent(s, e): s.last = e.position() * 2; s.seg(s.last, s.last)
    def mouseMoveEvent(s, e):
        if s.last is not None: n = e.position() * 2; s.seg(s.last, n); s.last = n
    def mouseReleaseEvent(s, e): s.last = None


class Pad(QDialog):
    def __init__(s, parent, src=None):
        super().__init__(parent); s.setWindowTitle('Desenhar parte'); s.img = QImage(640, 640, QImage.Format.Format_ARGB32_Premultiplied)
        s.img.fill(Qt.GlobalColor.transparent); s.bb = None; s.eraser = False; s.color = '#14213d'; s.out = None
        if src:
            im = qimg(src); k = min(640 / im.width(), 640 / im.height()); w, h = im.width() * k, im.height() * k
            p = QPainter(s.img); p.setRenderHint(RH.SmoothPixmapTransform); r = QRectF((640 - w) / 2, (640 - h) / 2, w, h); p.drawImage(r, im); p.end(); s.bb = r
        v = QVBoxLayout(s); s.cv = PadCanvas(s); v.addWidget(s.cv, 0, Qt.AlignmentFlag.AlignCenter)
        r = QHBoxLayout(); v.addLayout(r)
        bc = QPushButton('Cor'); bc.clicked.connect(s.pick); r.addWidget(bc)
        s.size = QSlider(Qt.Orientation.Horizontal); s.size.setRange(2, 40); s.size.setValue(8); r.addWidget(s.size, 1)
        s.be = QPushButton('Borracha'); s.be.clicked.connect(s.toggle); r.addWidget(s.be)
        bx = QPushButton('Limpar'); bx.clicked.connect(s.clear); r.addWidget(bx)
        r2 = QHBoxLayout(); v.addLayout(r2); ok = QPushButton('Usar desenho'); ok.setObjectName('go'); ok.clicked.connect(s.use); r2.addWidget(ok)
        ca = QPushButton('Cancelar'); ca.clicked.connect(s.reject); r2.addWidget(ca)
    def pick(s):
        c = QColorDialog.getColor(QColor(s.color), s)
        if c.isValid(): s.color = c.name()
    def toggle(s): s.eraser = not s.eraser; s.be.setText('Pincel' if s.eraser else 'Borracha')
    def clear(s): s.img.fill(Qt.GlobalColor.transparent); s.bb = None; s.cv.update()
    def use(s):
        if s.bb is not None:
            r = s.bb.toAlignedRect().intersected(s.img.rect())
            if r.width() > 1 and r.height() > 1: s.out = s.img.convertToFormat(QImage.Format.Format_ARGB32).copy(r)
        s.accept()


class CharEditor(QDialog):
    def __init__(s, app, cid):
        super().__init__(app); s.app = app; s.cid = cid; s.new = cid is None; s.setWindowTitle('Construtor de personagem')
        if s.new: name, s.parts = 'Meu personagem', tmpl('hum')
        else: name, s.parts = CH[cid]['name'], copy.deepcopy(CH[cid]['parts'])
        s.ksel = s.parts[0]['id']; s.kx, s.ky, s.zoom, s.arm, s.busy = 230, 170, 1.3, False, False; s.resize(1060, 700)
        h = QHBoxLayout(s); left = QVBoxLayout(); h.addLayout(left); s.cv = EdCanvas(s); left.addWidget(s.cv, 1)
        zr = QHBoxLayout(); left.addLayout(zr)
        for t, f in (('−', lambda: s.zoom_at(s.cv.width() / 2, s.cv.height() / 2, 1 / 1.25)), ('+', lambda: s.zoom_at(s.cv.width() / 2, s.cv.height() / 2, 1.25)), ('Enquadrar', s.fit)):
            b = QPushButton(t); b.clicked.connect(f); zr.addWidget(b)
        zr.addStretch()
        hint = QLabel('Arraste uma bolinha para mover a parte. Com Shift, só aquela parte se move e as ligadas a ela ficam no lugar.\n'
                      'Arraste o fundo (ou use o botão direito) para mover a câmera. A roda do mouse dá zoom.'); hint.setWordWrap(True); left.addWidget(hint)
        rw = QWidget(); r = QVBoxLayout(rw); sa = QScrollArea(); sa.setWidgetResizable(True); sa.setWidget(rw); sa.setFrameShape(QFrame.Shape.NoFrame)
        sa.setMinimumWidth(400); ro = QVBoxLayout(); ro.addWidget(sa, 1); h.addLayout(ro)
        s.ename = QLineEdit(name); s.ename.setMaxLength(16); r.addLayout(s.row('Nome', s.ename))
        if s.new:
            s.etpl = QComboBox(); [s.etpl.addItem(a, b) for a, b in (('Humanoide', 'hum'), ('Quadrúpede', 'quad'), ('Só um osso', 'vazio'))]
            s.etpl.activated.connect(s.on_tpl); r.addLayout(s.row('Começar com', s.etpl))
        s.pl = QListWidget(); s.pl.setMaximumHeight(210); s.pl.currentRowChanged.connect(s.on_row); r.addWidget(s.pl)
        r.addLayout(s.btns((('+ Parte', s.add), ('Espelhar', s.mirror), ('Remover', s.remove))))
        r.addLayout(s.btns((('📁 Imagem do computador', s.import_img), ('✏️ Desenhar', s.draw_new))))
        s.msg = QLabel(); s.msg.setWordWrap(True); r.addWidget(s.msg)
        s.pp = QWidget(); pv = QVBoxLayout(s.pp); pv.setContentsMargins(0, 0, 0, 0); r.addWidget(s.pp)
        s.fn = QLineEdit(); s.fn.setMaxLength(20); s.fn.textEdited.connect(lambda t: s.setp('n', t, True)); pv.addLayout(s.row('Nome da parte', s.fn))
        s.fpar = QComboBox(); s.fpar.activated.connect(lambda _: s.reparent(s.fpar.currentData())); pv.addLayout(s.row('Preso ao osso', s.fpar))
        s.flock = QComboBox(); s.flock.addItem('Normal: pode ser movida na animação', False); s.flock.addItem('Intocável: travada na animação', True)
        s.flock.activated.connect(lambda _: s.setp('lock', s.flock.currentData(), True)); pv.addLayout(s.row('Na animação', s.flock))
        s.fsh = QComboBox(); [s.fsh.addItem(a, b) for a, b in (('Linha', 'linha'), ('Oval', 'oval'), ('Retângulo', 'rect'), ('Círculo', 'circulo'), ('Imagem', 'img'), ('Invisível', 'nenhum'))]
        s.fsh.activated.connect(lambda _: s.setp('sh', s.fsh.currentData())); pv.addLayout(s.row('Forma', s.fsh))
        s.spx, s.spy, s.sox, s.soy = QDoubleSpinBox(), QDoubleSpinBox(), QDoubleSpinBox(), QDoubleSpinBox()
        for w_ in (s.spx, s.spy, s.sox, s.soy): w_.setRange(-2000, 2000); w_.setDecimals(1); w_.setSingleStep(1)
        s.spx.valueChanged.connect(lambda v: s.on_xy('x', v)); s.spy.valueChanged.connect(lambda v: s.on_xy('y', v))
        s.sox.valueChanged.connect(lambda v: s.on_off('ox', v)); s.soy.valueChanged.connect(lambda v: s.on_off('oy', v))
        s.spx.setToolTip('Para o lado, no eixo do osso ao qual a parte está presa'); s.spy.setToolTip('Ao longo do osso ao qual a parte está presa (para frente)')
        pv.addLayout(s.row('Posição X', s.spx)); pv.addLayout(s.row('Posição Y', s.spy))
        s.sl = {}
        for key, lab, lo, hi in (('len', 'Comprimento', 6, 400), ('w', 'Espessura', 2, 40), ('rad', 'Raio', 5, 40), ('sz', 'Tamanho da imagem', 16, 300), ('t', 'Posição na parte', 0, 100), ('rot', 'Giro da imagem', -180, 180)):
            w = QSlider(Qt.Orientation.Horizontal); w.setRange(lo, hi); w.valueChanged.connect(lambda v, k=key: s.on_slider(k, v))
            s.sl[key] = (s.row(lab, w, True), w); pv.addWidget(s.sl[key][0])
        s.rox = s.row('Deslocar imagem X', s.sox, True); s.roy = s.row('Deslocar imagem Y', s.soy, True); pv.addWidget(s.rox); pv.addWidget(s.roy)
        s.fface = QComboBox(); [s.fface.addItem(a, b) for a, b in (('Nenhum', 0), ('De frente', 1), ('De lado', 2))]
        s.fface.activated.connect(lambda _: s.setp('face', s.fface.currentData())); s.rface = s.row('Rosto', s.fface, True); pv.addWidget(s.rface)
        s.bcol = QPushButton('Cor da parte'); s.bcol.clicked.connect(s.pick_col); s.rcol = s.wrap(s.bcol); pv.addWidget(s.rcol)
        s.rimg = s.wrap(*s.mk_btns((('Editar desenho', s.edit_draw), ('Tirar fundo branco', s.rm_white)))); pv.addWidget(s.rimg)
        pv.addLayout(s.btns((('Para frente', lambda: s.zorder(1)), ('Para trás', lambda: s.zorder(-1)))))
        r.addStretch()
        bb = QHBoxLayout(); ro.addLayout(bb)
        sv = QPushButton('Salvar'); sv.setObjectName('go'); sv.clicked.connect(s.save); bb.addWidget(sv)
        ca = QPushButton('Cancelar'); ca.clicked.connect(s.reject); bb.addWidget(ca)
        if not s.new: s.bdel = QPushButton('Excluir'); s.bdel.clicked.connect(s.delete); bb.addWidget(s.bdel)
        s.fill_list(); s.load_props()

    # ---- helpers de interface ----
    def row(s, lab, w, as_widget=False):
        c = QWidget() if as_widget else None; l = QHBoxLayout(c) if as_widget else QHBoxLayout()
        if as_widget: l.setContentsMargins(0, 0, 0, 0)
        l.addWidget(QLabel(lab)); l.addWidget(w, 1); return c if as_widget else l
    def mk_btns(s, items):
        out = []
        for t, f in items: b = QPushButton(t); b.clicked.connect(f); out.append(b)
        return out
    def wrap(s, *ws):
        c = QWidget(); l = QHBoxLayout(c); l.setContentsMargins(0, 0, 0, 0)
        for w in ws: l.addWidget(w)
        return c
    def btns(s, items):
        l = QHBoxLayout()
        for b in s.mk_btns(items): l.addWidget(b)
        return l

    # ---- modelo ----
    def part(s, i): return next((x for x in s.parts if x['id'] == i), None)
    def bones(s): return [(x['id'], x['p'], x['len'], x['ang']) for x in s.parts]
    def q(s): return {'x': s.kx, 'y': s.ky, 's': s.zoom, 'r': 0.0, 'a': {x['id']: x['ang'] for x in s.parts}}
    def nid(s, extra=()):
        i = 1
        while any(x['id'] == 'p%d' % i for x in list(s.parts) + list(extra)): i += 1
        return 'p%d' % i
    def descendants(s, i):
        ids = {i}; ch = True
        while ch:
            ch = False
            for x in s.parts:
                if x['id'] not in ids and x['p'] in ids: ids.add(x['id']); ch = True
        return ids
    def depth(s, x):
        d = 0
        while x['p'] != 'r': x = s.part(x['p']); d += 1
        return d
    def fill_list(s):
        s.busy = True; s.pl.clear()
        for x in s.parts: s.pl.addItem('    ' * s.depth(x) + ('🔒 ' if x.get('lock') else '') + (x.get('n') or x['id']))
        s.pl.setCurrentRow(next((i for i, x in enumerate(s.parts) if x['id'] == s.ksel), 0)); s.busy = False
    def select(s, i): s.ksel = i; s.fill_list(); s.load_props(); s.cv.update()
    def on_row(s, r):
        if not s.busy and 0 <= r < len(s.parts): s.ksel = s.parts[r]['id']; s.load_props(); s.cv.update()
    def sync_len(s):
        p = s.part(s.ksel)
        if p:
            s.busy = True; s.sl['len'][1].setValue(round(p['len'])); s.spx.setValue(p['len'] * math.sin(p['ang'])); s.spy.setValue(p['len'] * math.cos(p['ang'])); s.busy = False
    def load_props(s):
        p = s.part(s.ksel); s.pp.setVisible(bool(p))
        if not p: return
        s.busy = True; s.fpar.clear(); s.fpar.addItem('Base do personagem', 'r'); ex = s.descendants(p['id'])
        for x in s.parts:
            if x['id'] not in ex: s.fpar.addItem('    ' * s.depth(x) + (x.get('n') or x['id']), x['id'])
        s.fpar.setCurrentIndex(max(0, s.fpar.findData(p['p']))); s.fn.setText(p.get('n', '')); s.fsh.setCurrentIndex(s.fsh.findData(p['sh']))
        vals = {'len': p['len'], 'w': p['w'], 'rad': p['rad'], 'sz': p.get('sz', 100), 't': round(p.get('t', 1) * 100), 'rot': p.get('rot', 0)}
        for k, v in vals.items(): s.sl[k][1].setValue(round(v))
        s.fface.setCurrentIndex(s.fface.findData(int(p.get('face', 0)))); img = p['sh'] == 'img'; c = p['sh'] == 'circulo'
        for k in ('sz', 't', 'rot'): s.sl[k][0].setVisible(img)
        s.sl['w'][0].setVisible(not img); s.sl['rad'][0].setVisible(c); s.rface.setVisible(c); s.rcol.setVisible(not img); s.rimg.setVisible(img)
        s.bcol.setStyleSheet('background:%s' % p['c']); s.flock.setCurrentIndex(1 if p.get('lock') else 0)
        s.spx.setValue(p['len'] * math.sin(p['ang'])); s.spy.setValue(p['len'] * math.cos(p['ang']))
        s.sox.setValue(p.get('ox', 0)); s.soy.setValue(p.get('oy', 0)); s.rox.setVisible(img); s.roy.setVisible(img); s.busy = False
    def setp(s, k, v, lst=False):
        p = s.part(s.ksel)
        if p and not s.busy: p[k] = v; s.cv.update(); (s.fill_list() if lst else s.load_props())
    def on_slider(s, k, v):
        p = s.part(s.ksel)
        if not p or s.busy: return
        if k == 't': p['t'] = v / 100
        else: p[k] = v
        s.cv.update()
    def on_xy(s, ax, v):
        """Posição da parte nos eixos do osso pai: X para o lado, Y ao longo do osso."""
        p = s.part(s.ksel)
        if not p or s.busy: return
        x, y = p['len'] * math.sin(p['ang']), p['len'] * math.cos(p['ang'])
        if ax == 'x': x = v
        else: y = v
        ln = math.hypot(x, y)
        if ln < 1: return
        p['len'], p['ang'] = ln, math.atan2(x, y); s.busy = True; s.sl['len'][1].setValue(round(ln)); s.busy = False; s.cv.update()
    def on_off(s, k, v):
        p = s.part(s.ksel)
        if p and not s.busy: p[k] = v; s.cv.update()
    def pick_col(s):
        p = s.part(s.ksel); c = QColorDialog.getColor(QColor(p['c']), s)
        if c.isValid(): p['c'] = c.name(); s.load_props(); s.cv.update()
    def on_tpl(s, _): s.parts = tmpl(s.etpl.currentData()); s.ksel = s.parts[0]['id']; s.fill_list(); s.load_props(); s.cv.update()

    # ---- câmera e movimento de partes ----
    def zoom_at(s, x, y, f):
        nz = max(.08, min(8.0, s.zoom * f)); s.kx = x - (x - s.kx) * nz / s.zoom; s.ky = y - (y - s.ky) * nz / s.zoom; s.zoom = nz; s.cv.update()
    def fit(s):
        """Enquadra o personagem inteiro na área de montagem."""
        if not s.parts: s.kx, s.ky, s.zoom = s.cv.width() / 2, s.cv.height() / 2, 1.3; s.cv.update(); return
        o = fk(s.q(), s.bones()); xs, ys = [0.0], [0.0]
        for x in s.parts:
            e = o[x['id']]; ext = 0
            if x['sh'] == 'img': ext = x.get('sz', 100) / 2; t = x.get('t', 1.0); cx_, cy_ = e['x0'] + (e['x1'] - e['x0']) * t, e['y0'] + (e['y1'] - e['y0']) * t
            else: cx_, cy_ = e['x1'], e['y1']; ext = x['rad'] * 1.7 if x['sh'] == 'circulo' else x['w'] / 2
            for px, py in ((e['x0'], e['y0']), (e['x1'], e['y1']), (cx_ - ext, cy_ - ext), (cx_ + ext, cy_ + ext)): xs.append(px); ys.append(py)
        bw, bh = max(xs) - min(xs), max(ys) - min(ys); W_, H_ = s.cv.width(), s.cv.height()
        s.zoom = max(.08, min(4.0, min((W_ - 60) / max(bw, 1), (H_ - 60) / max(bh, 1))))
        s.kx = W_ / 2 - (min(xs) + max(xs)) / 2 * s.zoom; s.ky = H_ / 2 - (min(ys) + max(ys)) / 2 * s.zoom; s.cv.update()
    def showEvent(s, e):
        super().showEvent(e); QTimer.singleShot(0, s.fit)
    def move_part(s, pid, lx, ly, pin=False):
        """Move a ponta de uma parte para (lx, ly). Com pin=True, as partes ligadas a ela ficam onde estavam."""
        part = s.part(pid)
        if not part: return
        bs = s.bones(); o = fk(s.q(), bs); b = o[pid]; kids = [x for x in s.parts if x['p'] == pid]
        pa = 0 if part['p'] == 'r' else o[part['p']]['abs']
        part['len'] = max(6, min(2000, round(math.hypot(lx - b['x0'], ly - b['y0'])))); part['ang'] = math.atan2(lx - b['x0'], ly - b['y0']) - pa
        if pin and kids:
            o2 = fk(s.q(), s.bones())  # geometria já com a parte movida
            for k in kids:
                old = o[k['id']]; sx, sy = o2[pid]['x1'], o2[pid]['y1']; dx, dy = old['x1'] - sx, old['y1'] - sy
                ab = math.atan2(dx, dy); k['len'] = max(6, math.hypot(dx, dy)); k['ang'] = ab - o2[pid]['abs']
                for g in s.parts:
                    if g['p'] == k['id']: g['ang'] -= ab - old['abs']
        s.sync_len()

    # ---- partes ----
    def reparent(s, newp):
        """Prende a parte selecionada a outro osso, mantendo a direção que ela tem na tela."""
        p = s.part(s.ksel)
        if not p or newp is None or newp == p['p']: return
        if newp != 'r' and (newp == p['id'] or newp in s.descendants(p['id'])): return
        o = fk(s.q(), s.bones()); ab = o[p['id']]['abs']; npa = 0 if newp == 'r' else o[newp]['abs']
        p['p'] = newp; p['ang'] = ab - npa
        out, done, rest = [], {'r'}, list(s.parts)  # pais sempre antes dos filhos
        while rest:
            mv = [x for x in rest if x['p'] in done]
            if not mv: out += rest; break
            out += mv; done |= {x['id'] for x in mv}; rest = [x for x in rest if x['id'] not in done]
        s.parts = out; s.fill_list(); s.load_props(); s.cv.update()
        s.msg.setText('Parte presa ao osso "%s". O ponto de ligação é a ponta dele.' % (('base do personagem') if newp == 'r' else (s.part(newp).get('n') or newp)))

    def add(s):
        par = s.part(s.ksel); i = s.nid()
        s.parts.append(dict(id=i, n='Parte ' + i[1:], p=par['id'] if par else 'r', len=40, ang=0.0, w=par['w'] if par else 9,
                            c=par['c'] if par else '#2a9d8f', sh='linha', rad=18, face=0, z=max([x['z'] for x in s.parts] + [0]) + 1))
        s.select(i)
    def remove(s):
        p = s.part(s.ksel)
        if not p: return
        ids = s.descendants(p['id'])
        s.parts = [x for x in s.parts if x['id'] not in ids]; s.select(s.parts[0]['id'] if s.parts else None)
        s.msg.setText('' if s.parts else 'Nenhuma parte. Clique em "+ Parte" para criar o primeiro osso.')
    def mirror(s):
        p = s.part(s.ksel)
        if not p: return
        o = fk(s.q(), s.bones()); pa = 0 if p['p'] == 'r' else o[p['p']]['abs']; ids = s.descendants(p['id']); nm, add = {}, []
        for x in s.parts:
            if x['id'] in ids:
                c = copy.deepcopy(x); c['id'] = s.nid(add); nm[x['id']] = c['id']
                c['p'] = p['p'] if x['id'] == p['id'] else nm[x['p']]
                c['ang'] = -x['ang'] - 2 * pa if x['id'] == p['id'] else -x['ang']; c['n'] = (x.get('n') or x['id']) + ' (espelho)'
                if x['sh'] == 'img': c['flip'] = not x.get('flip'); c['r0'] = -x.get('r0', 0); c['rot'] = -x.get('rot', 0); c['ox'] = -x.get('ox', 0)
                add.append(c)
        s.parts += add; s.select(nm[p['id']])
    def zorder(s, d):
        p = s.part(s.ksel)
        if p: p['z'] = max(x['z'] for x in s.parts) + 1 if d > 0 else min(x['z'] for x in s.parts) - 1; s.cv.update()

    # ---- imagens ----
    def new_img(s, im, name):
        par = s.part(s.ksel); i = s.nid(); b64 = to_b64(im)
        p = dict(id=i, n=name[:18] or 'Imagem', p=par['id'] if par else 'r', len=40, ang=0.0, w=9, c='#2a9d8f', sh='img', rad=18, face=0,
                 z=max([x['z'] for x in s.parts] + [0]) + 1, img=b64, sz=100, t=1.0, rot=0, r0=0.0)
        s.parts.append(p); p['r0'] = fk(s.q(), s.bones())[i]['abs']; s.select(i)
    def import_img(s):
        path = QFileDialog.getOpenFileName(s, 'Escolher imagem', '', 'Imagens (*.png *.jpg *.jpeg *.bmp *.gif *.webp)')[0]
        if not path: return
        im = QImage(path)
        if im.isNull(): s.msg.setText('Não foi possível abrir essa imagem.'); return
        if max(im.width(), im.height()) > 1024: im = im.scaled(1024, 1024, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        s.new_img(im, os.path.splitext(os.path.basename(path))[0]); s.msg.setText('Imagem adicionada. Arraste a bolinha para posicionar.')
    def draw_new(s):
        d = Pad(s)
        if d.exec() and d.out is not None: s.new_img(d.out, 'Desenho')
    def edit_draw(s):
        p = s.part(s.ksel)
        if p and p.get('img'):
            d = Pad(s, p['img'])
            if d.exec() and d.out is not None: p['img'] = to_b64(d.out); s.cv.update()
    def rm_white(s):
        import numpy as np
        p = s.part(s.ksel)
        if not p or not p.get('img'): return
        im = qimg(p['img']).convertToFormat(QImage.Format.Format_RGBA8888); w, h = im.width(), im.height()
        a = np.frombuffer(im.constBits(), np.uint8).reshape(h, im.bytesPerLine())[:, :w * 4].reshape(h, w, 4).copy()
        a[(a[..., 0] > 225) & (a[..., 1] > 225) & (a[..., 2] > 225), 3] = 0
        p['img'] = to_b64(QImage(a.data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()); s.cv.update()

    # ---- salvar ----
    def save(s):
        if not s.parts: s.msg.setText('Adicione pelo menos uma parte antes de salvar.'); return
        name = s.ename.text().strip() or 'Meu personagem'
        if s.new:
            cid = max(CH, default=0) + 1; CH[cid] = {'id': cid, 'name': name, 'parts': s.parts}; old = None
        else:
            cid = s.cid; old = {x['id']: x['ang'] for x in CH[cid]['parts']}; CH[cid]['name'] = name; CH[cid]['parts'] = s.parts
        s.accept(); s.app.after_char(cid, old, s.new)
    def delete(s):
        if not s.arm: s.arm = True; s.bdel.setText('Clique de novo'); return
        s.accept(); s.app.drop_char(s.cid)


def smoke():
    """Teste rápido usado no empacotamento: abre a janela e confere as dependências."""
    try:
        import numpy, imageio_ffmpeg
        return 0 if os.path.exists(imageio_ffmpeg.get_ffmpeg_exe()) else 1
    except Exception:
        return 1


def apply_theme(app):
    """Tema escuro em tons de cinza com destaque laranja (igual em qualquer modo do Windows)."""
    app.setStyle('Fusion')
    try: app.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    except Exception: pass
    pal = QPalette(); R = QPalette.ColorRole
    for role, col in ((R.Window, '#1c1e22'), (R.WindowText, UI_TXT), (R.Base, '#17181b'), (R.AlternateBase, '#24272c'), (R.Text, UI_TXT),
                      (R.Button, '#2d3138'), (R.ButtonText, UI_TXT), (R.Highlight, UI_ACC), (R.HighlightedText, '#ffffff'),
                      (R.ToolTipBase, '#2d3138'), (R.ToolTipText, UI_TXT), (R.PlaceholderText, '#6f7681'), (R.Link, '#5aa2ff'), (R.BrightText, '#ffffff'),
                      (R.Light, '#3a3f48'), (R.Midlight, '#32363d'), (R.Mid, '#32363d'), (R.Dark, '#15161a'), (R.Shadow, '#0e0f11')):
        pal.setColor(role, QColor(col))
    for role in (R.WindowText, R.Text, R.ButtonText): pal.setColor(QPalette.ColorGroup.Disabled, role, QColor('#6c717a'))
    app.setPalette(pal); app.setStyleSheet(QSS)


def main():
    app = QApplication(sys.argv); apply_theme(app); load_chars()
    w = Main(); w.show()
    if os.environ.get('MB_SMOKE'):
        app.processEvents(); sys.exit(smoke())
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
