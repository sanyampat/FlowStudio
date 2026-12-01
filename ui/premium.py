"""Presentation-only widgets. No interception, HID or persistence changes."""
import os
from PySide6.QtCore import Qt, QEvent, QPoint, QRect, QTimer, QPropertyAnimation, QEasingCurve
from PySide6.QtWidgets import (QWidget, QFrame, QLabel, QPushButton, QHBoxLayout,
    QVBoxLayout, QBoxLayout, QGraphicsOpacityEffect, QApplication, QSizePolicy)

ANIMATE = os.environ.get('FLOW_REDUCED_MOTION') != '1'
NATIVE = os.environ.get('FLOW_NATIVE_TITLEBAR') == '1'

class AdaptiveRow(QBoxLayout):
    """Reflow the same widgets, without recreating editors or losing selection."""
    def __init__(self, threshold=780, parent=None):
        super().__init__(QBoxLayout.Direction.LeftToRight, parent)
        self.threshold = threshold
        self.setSpacing(12)
    def adapt(self, width):
        direction = QBoxLayout.Direction.TopToBottom if width < self.threshold else QBoxLayout.Direction.LeftToRight
        if self.direction() != direction: self.setDirection(direction)

class TitleBar(QFrame):
    def __init__(self, window):
        super().__init__(); self.window=window; self.offset=None
        self.setObjectName('titleBar'); self.setFixedHeight(42)
        l=QHBoxLayout(self); l.setContentsMargins(12,0,4,0); l.setSpacing(4)
        mark=QLabel('F'); mark.setObjectName('windowMark'); mark.setAlignment(Qt.AlignmentFlag.AlignCenter); mark.setFixedSize(24,24); l.addWidget(mark)
        self.caption=QLabel(window.windowTitle()); self.caption.setObjectName('windowCaption'); l.addWidget(self.caption,1)
        for w in (mark,self.caption): w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.min_btn=self.make('−','Minimize',window.showMinimized,l)
        self.max_btn=self.make('□','Maximize',self.toggle_max,l)
        self.close_btn=self.make('×','Close FLOW Studio',window.close,l); self.close_btn.setObjectName('windowClose')
        window.windowTitleChanged.connect(self.caption.setText)
    def make(self,text,name,fn,layout):
        b=QPushButton(text); b.setObjectName('windowButton'); b.setFixedSize(43,34); b.setToolTip(name); b.setAccessibleName(name); b.clicked.connect(fn); layout.addWidget(b); return b
    def sync(self):
        maximized=self.window.isMaximized(); self.max_btn.setText('❐' if maximized else '□'); self.max_btn.setToolTip('Restore' if maximized else 'Maximize'); self.max_btn.setAccessibleName(self.max_btn.toolTip())
    def toggle_max(self):
        if self.window.isMaximized(): self.window.showNormal()
        else: self.window.showMaximized()
        self.sync()
    def mouseDoubleClickEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton: self.toggle_max(); event.accept()
        else: super().mouseDoubleClickEvent(event)
    def mousePressEvent(self,event):
        if event.button()!=Qt.MouseButton.LeftButton: return super().mousePressEvent(event)
        self.offset=None
        handle=self.window.windowHandle()
        if handle is not None and handle.startSystemMove(): event.accept(); return
        if not self.window.isMaximized(): self.offset=event.globalPosition().toPoint()-self.window.frameGeometry().topLeft()
        event.accept()
    def mouseMoveEvent(self,event):
        if self.offset is not None and event.buttons() & Qt.MouseButton.LeftButton: self.window.move(event.globalPosition().toPoint()-self.offset)
    def mouseReleaseEvent(self,event): self.offset=None; super().mouseReleaseEvent(event)

class EdgeGrip(QWidget):
    """Use native system resize when available; manual fallback otherwise."""
    def __init__(self, parent, window, edges, cursor):
        super().__init__(parent); self.window=window; self.edges=edges; self.drag=None; self.setCursor(cursor)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
    def mousePressEvent(self,e):
        if e.button()!=Qt.MouseButton.LeftButton or self.window.isMaximized(): return
        self.drag=None
        handle=self.window.windowHandle()
        if handle is not None and handle.startSystemResize(self.edges): e.accept(); return
        self.drag=(e.globalPosition().toPoint(),QRect(self.window.geometry())); e.accept()
    def mouseMoveEvent(self,e):
        if self.drag is None or not e.buttons() & Qt.MouseButton.LeftButton: return
        start,r=self.drag; d=e.globalPosition().toPoint()-start; g=QRect(r)
        if self.edges & Qt.Edge.LeftEdge: g.setLeft(min(r.left()+d.x(),r.right()-self.window.minimumWidth()+1))
        if self.edges & Qt.Edge.RightEdge: g.setRight(max(r.right()+d.x(),r.left()+self.window.minimumWidth()-1))
        if self.edges & Qt.Edge.TopEdge: g.setTop(min(r.top()+d.y(),r.bottom()-self.window.minimumHeight()+1))
        if self.edges & Qt.Edge.BottomEdge: g.setBottom(max(r.bottom()+d.y(),r.top()+self.window.minimumHeight()-1))
        self.window.setGeometry(g)
    def mouseReleaseEvent(self,e): self.drag=None; super().mouseReleaseEvent(e)

class Chrome:
    def __init__(self,window,root):
        self.window=window; self.root=root; self.grips=[]
        if NATIVE: return
        E=Qt.Edge; C=Qt.CursorShape
        for edges,cursor in [(E.TopEdge,C.SizeVerCursor),(E.BottomEdge,C.SizeVerCursor),(E.LeftEdge,C.SizeHorCursor),(E.RightEdge,C.SizeHorCursor),
            (E.TopEdge|E.LeftEdge,C.SizeFDiagCursor),(E.TopEdge|E.RightEdge,C.SizeBDiagCursor),(E.BottomEdge|E.LeftEdge,C.SizeBDiagCursor),(E.BottomEdge|E.RightEdge,C.SizeFDiagCursor)]:
            self.grips.append(EdgeGrip(root,window,edges,cursor))
    def update(self):
        if not self.grips: return
        w,h=self.root.width(),self.root.height(); n=5; k=12
        rects=[(k,0,w-2*k,n),(k,h-n,w-2*k,n),(0,k,n,h-2*k),(w-n,k,n,h-2*k),(0,0,k,k),(w-k,0,k,k),(0,h-k,k,k),(w-k,h-k,k,k)]
        for grip,r in zip(self.grips,rects):
            grip.setGeometry(*r); grip.setVisible(not self.window.isMaximized()); grip.raise_()

class PageTransition:
    def __init__(self,stack): self.stack=stack; self.anim=None; self.page=None
    def clear(self):
        if self.anim is not None: self.anim.stop(); self.anim.deleteLater(); self.anim=None
        if self.page is not None: self.page.setGraphicsEffect(None); self.page=None
    def show(self,index):
        if self.stack.currentIndex()==index: return
        self.clear(); self.stack.setCurrentIndex(index)
        if not ANIMATE or not self.stack.isVisible(): return
        self.page=self.stack.currentWidget(); effect=QGraphicsOpacityEffect(self.page); effect.setOpacity(.78); self.page.setGraphicsEffect(effect)
        self.anim=QPropertyAnimation(effect,b'opacity',self.stack); self.anim.setDuration(145); self.anim.setStartValue(.78); self.anim.setEndValue(1.0); self.anim.setEasingCurve(QEasingCurve.Type.OutCubic); self.anim.finished.connect(self.clear); self.anim.start()

class Toast(QFrame):
    """A non-interactive message strip above the engine footer; never obscures controls."""
    def __init__(self,parent=None):
        super().__init__(parent); self.setObjectName('toast'); self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        l=QHBoxLayout(self); l.setContentsMargins(12,6,12,6); l.setSpacing(8)
        self.symbol=QLabel('✓'); self.symbol.setObjectName('toastSymbol'); l.addWidget(self.symbol)
        self.message=QLabel(''); self.message.setTextFormat(Qt.TextFormat.PlainText); self.message.setWordWrap(True); l.addWidget(self.message,1)
        self.timer=QTimer(self); self.timer.setSingleShot(True); self.timer.timeout.connect(self.hide)
        self.effect=QGraphicsOpacityEffect(self); self.setGraphicsEffect(self.effect); self.anim=QPropertyAnimation(self.effect,b'opacity',self); self.anim.setDuration(180); self.anim.setEasingCurve(QEasingCurve.Type.OutCubic); self.hide()
    def notify(self,message,kind='success'):
        self.message.setText(message); self.symbol.setText('✓' if kind=='success' else 'i'); self.setProperty('kind',kind); self.style().unpolish(self); self.style().polish(self)
        self.anim.stop(); self.effect.setOpacity(1); self.show()
        if ANIMATE:
            self.anim.setStartValue(.1); self.anim.setEndValue(1.0); self.anim.start()
        self.timer.start(3000)

# Curated success/information events only; never turn arbitrary macro text or errors into success messages.
def toast_for_log(message):
    if message.startswith('Profile saved: '): return (message,'success')
    if message in ('Macro library saved.','Application profile rules saved.','Gesture configuration saved. Restart engine to apply.','Copied hardware session diagnostics to clipboard.','Hardware preferences saved locally.'):
        return (message,'success')
    if message in ('Engine stopped.','Shortcut recording stopped.','Macro Studio: assignment copied; save profile to persist.'):
        return (message,'info')
    return None
