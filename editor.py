"""Construtor de personagem (partes, articulações, imagens e desenho livre)."""
import os, math, copy
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QPainter, QColor, QPen, QImage
from PySide6.QtWidgets import (QDialog, QWidget, QHBoxLayout, QVBoxLayout, QPushButton, QSlider, QLabel, QComboBox,
                               QColorDialog, QFileDialog, QLineEdit, QListWidget, QMessageBox, QCheckBox)
import mexe_boneco as mb
from mexe_boneco import PI, SK, CH, LB, fk, W, draw_parts, qimg, to_b64, st, circ, RH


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
    def __init__(s, ed): super().__init__(); s.ed = ed; s.setFixedSize(460, 400)
    def paintEvent(s, e):
        ed = s.ed; p = QPainter(s); p.setRenderHints(RH.Antialiasing | RH.SmoothPixmapTransform); p.fillRect(s.rect(), QColor('white'))
        p.setPen(QPen(QColor(120, 140, 170, 50), 1))
        for i in range(0, 461, 40): p.drawLine(i, 0, i, 400)
        for j in range(0, 401, 40): p.drawLine(0, j, 460, j)
        q = ed.q(); p.save(); p.translate(ed.kx, ed.ky); p.scale(1.3, 1.3); draw_parts(p, ed.parts, q); p.restore()
        o = fk(q, ed.bones())
        for x in ed.parts:
            wx, wy = W(q, o[x['id']]['x1'], o[x['id']]['y1']); on = x['id'] == ed.ksel
            st(p, '#ffb703' if on else '#ff5d3a', mb.INK if on else '#ffffff', 2.5); circ(p, wx, wy, 9 if on else 7)
        st(p, mb.INK, None); circ(p, ed.kx, ed.ky, 8)
    def mousePressEvent(s, e):
        ed = s.ed; q = ed.q(); o = fk(q, ed.bones()); x, y = e.position().x(), e.position().y(); ed.kd = None
        for part in reversed(ed.parts):
            wx, wy = W(q, o[part['id']]['x1'], o[part['id']]['y1'])
            if math.hypot(x - wx, y - wy) < 14: ed.kd = part['id']; ed.select(part['id']); break
        if not ed.kd and math.hypot(x - ed.kx, y - ed.ky) < 14: ed.kd = 'root'
        s.update()
    def mouseMoveEvent(s, e):
        ed = s.ed
        if not ed.kd: return
        x, y = e.position().x(), e.position().y()
        if ed.kd == 'root': ed.kx, ed.ky = max(20, min(440, x)), max(20, min(380, y))
        else:
            q = ed.q(); o = fk(q, ed.bones()); part = ed.part(ed.kd); lx, ly = (x - ed.kx) / 1.3, (y - ed.ky) / 1.3
            pa = 0 if part['p'] == 'r' else o[part['p']]['abs']; b = o[part['id']]
            part['len'] = max(6, min(140, round(math.hypot(lx - b['x0'], ly - b['y0']))))
            part['ang'] = math.atan2(lx - b['x0'], ly - b['y0']) - pa; ed.sync_len()
        s.update()
    def mouseReleaseEvent(s, e): s.ed.kd = None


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
        s.ksel = s.parts[0]['id']; s.kx, s.ky, s.kd, s.arm, s.busy = 230, 170, None, False, False
        h = QHBoxLayout(s); left = QVBoxLayout(); h.addLayout(left); s.cv = EdCanvas(s); left.addWidget(s.cv)
        hint = QLabel('Arraste a bolinha de uma parte para mudar o ângulo e o tamanho.\nArraste o ponto escuro para mover o personagem.'); left.addWidget(hint); left.addStretch()
        r = QVBoxLayout(); h.addLayout(r)
        s.ename = QLineEdit(name); s.ename.setMaxLength(16); r.addLayout(s.row('Nome', s.ename))
        if s.new:
            s.etpl = QComboBox(); [s.etpl.addItem(a, b) for a, b in (('Humanoide', 'hum'), ('Quadrúpede', 'quad'), ('Só um osso', 'vazio'))]
            s.etpl.activated.connect(s.on_tpl); r.addLayout(s.row('Começar com', s.etpl))
        s.pl = QListWidget(); s.pl.setMaximumHeight(130); s.pl.currentRowChanged.connect(s.on_row); r.addWidget(s.pl)
        r.addLayout(s.btns((('+ Parte', s.add), ('Espelhar', s.mirror), ('Remover', s.remove))))
        r.addLayout(s.btns((('📁 Imagem do computador', s.import_img), ('✏️ Desenhar', s.draw_new))))
        s.msg = QLabel(); r.addWidget(s.msg)
        s.pp = QWidget(); pv = QVBoxLayout(s.pp); pv.setContentsMargins(0, 0, 0, 0); r.addWidget(s.pp)
        s.fn = QLineEdit(); s.fn.setMaxLength(20); s.fn.textEdited.connect(lambda t: s.setp('n', t, True)); pv.addLayout(s.row('Nome da parte', s.fn))
        s.fsh = QComboBox(); [s.fsh.addItem(a, b) for a, b in (('Linha', 'linha'), ('Oval', 'oval'), ('Retângulo', 'rect'), ('Círculo', 'circulo'), ('Imagem', 'img'))]
        s.fsh.activated.connect(lambda _: s.setp('sh', s.fsh.currentData())); pv.addLayout(s.row('Forma', s.fsh))
        s.sl = {}
        for key, lab, lo, hi in (('len', 'Comprimento', 6, 140), ('w', 'Espessura', 2, 40), ('rad', 'Raio', 5, 40), ('sz', 'Tamanho da imagem', 16, 300), ('t', 'Posição na parte', 0, 100), ('rot', 'Giro da imagem', -180, 180)):
            w = QSlider(Qt.Orientation.Horizontal); w.setRange(lo, hi); w.valueChanged.connect(lambda v, k=key: s.on_slider(k, v))
            s.sl[key] = (s.row(lab, w, True), w); pv.addWidget(s.sl[key][0])
        s.fface = QComboBox(); [s.fface.addItem(a, b) for a, b in (('Nenhum', 0), ('De frente', 1), ('De lado', 2))]
        s.fface.activated.connect(lambda _: s.setp('face', s.fface.currentData())); s.rface = s.row('Rosto', s.fface, True); pv.addWidget(s.rface)
        s.bcol = QPushButton('Cor da parte'); s.bcol.clicked.connect(s.pick_col); s.rcol = s.wrap(s.bcol); pv.addWidget(s.rcol)
        s.rimg = s.wrap(*s.mk_btns((('Editar desenho', s.edit_draw), ('Tirar fundo branco', s.rm_white)))); pv.addWidget(s.rimg)
        pv.addLayout(s.btns((('Para frente', lambda: s.zorder(1)), ('Para trás', lambda: s.zorder(-1)))))
        r.addStretch()
        bb = QHBoxLayout(); r.addLayout(bb)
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
    def q(s): return {'x': s.kx, 'y': s.ky, 's': 1.3, 'r': 0.0, 'a': {x['id']: x['ang'] for x in s.parts}}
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
        for x in s.parts: s.pl.addItem('    ' * s.depth(x) + (x.get('n') or x['id']))
        s.pl.setCurrentRow(next((i for i, x in enumerate(s.parts) if x['id'] == s.ksel), 0)); s.busy = False
    def select(s, i): s.ksel = i; s.fill_list(); s.load_props(); s.cv.update()
    def on_row(s, r):
        if not s.busy and 0 <= r < len(s.parts): s.ksel = s.parts[r]['id']; s.load_props(); s.cv.update()
    def sync_len(s):
        p = s.part(s.ksel)
        if p: s.sl['len'][1].blockSignals(True); s.sl['len'][1].setValue(p['len']); s.sl['len'][1].blockSignals(False)
    def load_props(s):
        p = s.part(s.ksel); s.pp.setVisible(bool(p))
        if not p: return
        s.busy = True; s.fn.setText(p.get('n', '')); s.fsh.setCurrentIndex(s.fsh.findData(p['sh']))
        vals = {'len': p['len'], 'w': p['w'], 'rad': p['rad'], 'sz': p.get('sz', 100), 't': round(p.get('t', 1) * 100), 'rot': p.get('rot', 0)}
        for k, v in vals.items(): s.sl[k][1].setValue(round(v))
        s.fface.setCurrentIndex(s.fface.findData(int(p.get('face', 0)))); img = p['sh'] == 'img'; c = p['sh'] == 'circulo'
        for k in ('sz', 't', 'rot'): s.sl[k][0].setVisible(img)
        s.sl['w'][0].setVisible(not img); s.sl['rad'][0].setVisible(c); s.rface.setVisible(c); s.rcol.setVisible(not img); s.rimg.setVisible(img)
        s.bcol.setStyleSheet('background:%s' % p['c']); s.busy = False
    def setp(s, k, v, lst=False):
        p = s.part(s.ksel)
        if p and not s.busy: p[k] = v; s.cv.update(); (s.fill_list() if lst else s.load_props())
    def on_slider(s, k, v):
        p = s.part(s.ksel)
        if not p or s.busy: return
        if k == 't': p['t'] = v / 100
        else: p[k] = v
        s.cv.update()
    def pick_col(s):
        p = s.part(s.ksel); c = QColorDialog.getColor(QColor(p['c']), s)
        if c.isValid(): p['c'] = c.name(); s.load_props(); s.cv.update()
    def on_tpl(s, _): s.parts = tmpl(s.etpl.currentData()); s.ksel = s.parts[0]['id']; s.fill_list(); s.load_props(); s.cv.update()

    # ---- partes ----
    def add(s):
        par = s.part(s.ksel); i = s.nid()
        s.parts.append(dict(id=i, n='Parte ' + i[1:], p=par['id'] if par else 'r', len=40, ang=0.0, w=par['w'] if par else 9,
                            c=par['c'] if par else '#2a9d8f', sh='linha', rad=18, face=0, z=max([x['z'] for x in s.parts] + [0]) + 1))
        s.select(i)
    def remove(s):
        p = s.part(s.ksel)
        if not p: return
        ids = s.descendants(p['id'])
        if len(ids) >= len(s.parts): return
        s.parts = [x for x in s.parts if x['id'] not in ids]; s.select(s.parts[0]['id'])
    def mirror(s):
        p = s.part(s.ksel)
        if not p: return
        o = fk(s.q(), s.bones()); pa = 0 if p['p'] == 'r' else o[p['p']]['abs']; ids = s.descendants(p['id']); nm, add = {}, []
        for x in s.parts:
            if x['id'] in ids:
                c = copy.deepcopy(x); c['id'] = s.nid(add); nm[x['id']] = c['id']
                c['p'] = p['p'] if x['id'] == p['id'] else nm[x['p']]
                c['ang'] = -x['ang'] - 2 * pa if x['id'] == p['id'] else -x['ang']; c['n'] = (x.get('n') or x['id']) + ' (espelho)'
                if x['sh'] == 'img': c['flip'] = not x.get('flip'); c['r0'] = -x.get('r0', 0); c['rot'] = -x.get('rot', 0)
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
        name = s.ename.text().strip() or 'Meu personagem'
        if s.new:
            cid = max(CH, default=0) + 1; CH[cid] = {'id': cid, 'name': name, 'parts': s.parts}; old = None
        else:
            cid = s.cid; old = {x['id']: x['ang'] for x in CH[cid]['parts']}; CH[cid]['name'] = name; CH[cid]['parts'] = s.parts
        s.accept(); s.app.after_char(cid, old, s.new)
    def delete(s):
        if not s.arm: s.arm = True; s.bdel.setText('Clique de novo'); return
        s.accept(); s.app.drop_char(s.cid)
