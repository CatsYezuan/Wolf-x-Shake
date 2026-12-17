import math, random, time, re, multiprocessing as mp, queue
from collections import deque


import numpy as np


def receive(q, address, net, station, channel):
    try:
        from obspy.clients.seedlink.easyseedlink import EasySeedLinkClient
        class Reader(EasySeedLinkClient):
            locked = None
            def on_data(self, trace):
                s = trace.stats
                if (s.network, s.station, s.channel) != (net, station, channel):
                    return
                if self.locked is None:
                    self.locked = trace.id
                if trace.id == self.locked:
                    q.put((trace.id, float(s.starttime), float(s.sampling_rate), trace.data.copy()))
            def on_seedlink_error(self):
                raise RuntimeError('SeedLink 接收异常')
        client = Reader(address)
        client.select_stream(net, station, channel)
        client.run()
        q.put('服务器已结束传输')
    except Exception as error:
        q.put(str(error) or type(error).__name__)


class Signal:
    def __init__(self):
        self.end = self.rate = None
        self.samples = deque()
    def add(self, start, rate, data):
        x = np.asarray(data, dtype=float)
        if not 0 < rate <= 10000 or not np.isfinite(x).all() or not len(x):
            raise ValueError('波形数据无效')
        if self.rate != rate or abs(start-self.end)*rate > .51:
            if self.rate == rate and start + len(x)/rate <= self.end:
                return False
            self.samples = deque(maxlen=max(2, round(rate*12)))
        self.samples.extend(x)
        self.end, self.rate = start + len(x)/rate, rate
        return True
    def read(self, reference):
        x = np.array(self.samples)
        tail = x[-max(2,round(self.rate*2)):]
        rms = float(np.std(tail))
        return x-x.mean(), rms, min(100, round(100*rms/reference))

from PyQt6.QtCore import Qt,QTimer,QPointF,QRectF
from PyQt6.QtGui import QColor,QPainter,QPen,QFont,QPainterPath,QPixmap,QIcon,QLinearGradient,QImage
from PyQt6.QtWidgets import (QApplication,QWidget,QLabel,QFrame,QLineEdit,QPushButton,
    QHBoxLayout,QVBoxLayout,QComboBox,QCheckBox,QProgressBar,QScrollArea)
import dg_readonly as dg

sky='#297bc3'
pink='#c24882'
white='#243653'
sub='#586d8a'
style="""
QWidget {color:#243653;font:14px "Microsoft YaHei UI";background:transparent}
QWidget#base,QScrollArea {background:qlineargradient(x1:0,y1:0,x2:1,y2:0.65,stop:0 #dfF2ff,stop:0.6 #eef5ff,stop:1 #ffe9f3);border:0}
QFrame#card {background:#ffffff;border:1px solid #d9e6f5;border-radius:18px}
QPushButton,QLineEdit,QComboBox {background:#f7fbff;border:1px solid #cfdeee;border-radius:8px;padding:8px 11px;min-height:20px}
QLineEdit:focus,QComboBox:focus {border-color:#297bc3}
QPushButton {font-weight:600;background:#eaf4ff}
QPushButton:hover {background:#d5eaff}
QPushButton#main {background:#b5e1ff;color:#203d60;border-color:#a2d8ff}
QPushButton#main:hover {background:#92cdfb}
QComboBox QAbstractItemView {background:#ffffff;selection-background-color:#cce9ff}
QComboBox:disabled,QCheckBox:disabled {color:#74849e}
QCheckBox {spacing:7px;font-size:12px;color:#536986}
QCheckBox::indicator {width:13px;height:13px;border-radius:4px;border:1px solid #92abc5;background:#f7fbff}
QCheckBox::indicator:checked {background:#297bc3;border:2px solid #398ad0}
QProgressBar {background:#eaf1fa;border:0;border-radius:3px}
QProgressBar::chunk {background:#297bc3;border-radius:3px}
QToolTip {color:#243653;background:#d9e6f5}
"""
def layout(parent=None,h=False,gap=12,pad=0):
    box=(QHBoxLayout if h else QVBoxLayout)(parent)
    box.setContentsMargins(pad,pad,pad,pad)
    box.setSpacing(gap)
    return box

def card(box,stretch=0):
    f=QFrame()
    f.setObjectName('card')
    box.addWidget(f,stretch)
    return layout(f,pad=20)

def label(box,text,size=14,color=white,bold=False):
    w=QLabel(text)
    w.setTextFormat(Qt.TextFormat.PlainText)
    w.setStyleSheet(f'font-size:{size}px;color:{color};font-weight:{600 if bold else 400}')
    box.addWidget(w)
    return w

def button(box,text,action,primary=False):
    b=QPushButton(text)
    if primary:b.setObjectName('main')
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.clicked.connect(action)
    box.addWidget(b)
    return b

def bar(box,color=sky):
    p=QProgressBar()
    p.setTextVisible(False)
    p.setFixedHeight(6)
    p.setValue(0)
    p.setStyleSheet('QProgressBar::chunk{background:'+color+';border-radius:3px}')
    box.addWidget(p)
    return p

def logo():
    pix=QPixmap(80,80)
    pix.fill(Qt.GlobalColor.transparent)
    p=QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    gradient=QLinearGradient(0,0,76,65)
    gradient.setColorAt(0,QColor('#90d7ff'))
    gradient.setColorAt(1,QColor('#ffc2de'))
    p.setBrush(gradient)
    p.drawRoundedRect(0,0,80,80,23,23)
    p.setPen(QPen(QColor('#203d60'),6,cap=Qt.PenCapStyle.RoundCap))
    for i,height in enumerate([10,28,49,22,9]):
        p.drawLine(16+12*i,40-height//2,16+12*i,40+height//2)
    p.end()
    pix.setDevicePixelRatio(2)
    return pix

class Plot(QWidget):
    data=None
    def __init__(self):
        super().__init__()
        self.setMinimumSize(435,205)
        self.setMouseTracking(True)
        self.hover=None
    def mouseMoveEvent(self,event):
        self.hover=event.position().x()
        self.update()
    def leaveEvent(self,event):
        self.hover=None
        self.update()
    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setFont(QFont('Consolas',9))
        l,t=59,15
        w,h=self.width()-l-16,self.height()-48
        mid=t+h/2
        x=self.data
        peak=max(1,float(np.max(np.abs(x)))) if x is not None else 1
        base=10**math.floor(math.log10(peak))
        limit=next(a*base for a in [1,1.5,2,3,5,7.5,10] if a*base>=peak)
        for j in range(13):
            a=l+round(j*w/12)
            p.setPen(QColor('#dfeaf6' if j%2==0 else '#f0f5fb'))
            p.drawLine(a,t,a,t+h)
            if j%2==0:
                p.setPen(QColor(sub))
                p.drawText(a-13,t+h+23,str(j-12)+'s')
        for j in range(9):
            b=t+round(j*h/8)
            p.setPen(QColor('#b3cfea' if j==4 else '#e8f0fa'))
            p.drawLine(l,b,l+w,b)
            if j%2==0 and x is not None:
                p.setPen(QColor(sub))
                p.drawText(QRectF(0,b-10,l-9,20),Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter,f'{(4-j)*limit/4:.4g}')
        if x is None:
            p.setPen(QColor(sub))
            p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,'暂无波形')
            return
        n=len(x)
        dx=w/max(1,self.capacity-1)
        start=l+w-(n-1)*dx
        indices=np.arange(n)
        if n>w*4:
            stride=n//w
            a=x[:stride*w].reshape(w,stride)
            ids=np.arange(w)*stride
            indices=np.r_[np.sort(np.r_[ids+a.argmin(1),ids+a.argmax(1)]),np.arange(w*stride,n)]
        ys=mid-x*(h*.47/limit)
        path=QPainterPath(QPointF(start,ys[0]))
        for i in indices:path.lineTo(start+i*dx,ys[i])
        p.setPen(QPen(QColor(84,174,246,42),4.5))
        p.drawPath(path)
        p.setPen(QPen(QColor('#479fe6'),1.7))
        p.drawPath(path)
        a=l+w
        i=n-1
        if self.hover is not None and start<=self.hover<=a:
            i=min(n-1,round((self.hover-start)/dx))
            a=start+i*dx
            p.setPen(QColor('#76aacf'))
            p.drawLine(QPointF(a,t),QPointF(a,t+h))
            r=QRectF(min(a+6,l+w-163),t,163,28)
            p.fillRect(r,QColor('#dcedff'))
            p.setPen(QColor(white))
            p.drawText(r,Qt.AlignmentFlag.AlignCenter,f'{(i+1-n)*12/self.capacity:.2f}s   {x[i]:,.1f}')
        p.setBrush(QColor(sky))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(a,ys[i]),4,4)


class PairArea(QLabel):
    def paintEvent(self,event):
        super().paintEvent(event)
        if not self.text():return
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(self.width()/2,self.height()/2-43)
        p.setPen(QPen(QColor(sky),2))
        for _ in range(4):
            p.drawLine(-17,-9,-17,-17)
            p.drawLine(-17,-17,-9,-17)
            p.rotate(90)
        p.drawLine(-13,0,13,0)
        p.setPen(QPen(QColor('#d879a4'),2))
        for x in (-9,-5,1,5,9):
            p.drawLine(x,-10,x,-4)
            p.drawLine(x,4,x,10)

class Window(QScrollArea):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Wolf x shake   ·   波形监视器')
        self.setWindowIcon(QIcon(logo()))
        self.setWidgetResizable(True)
        base=QWidget()
        base.setObjectName('base')
        self.setWidget(base)
        page=layout(base,gap=20,pad=24)
        head=layout(h=True)
        page.addLayout(head)
        label(head,'').setPixmap(logo())
        label(head,'Wolf x shake',24,white,True)
        label(head,'波形监视器',15,sub)
        head.addStretch()
        label(head,'●   只读监测',13,sky)
        label(head,'   /   ',14,'#98abc7')
        self.clock=label(head,'00:00:00',17,white,True)
        main=layout(h=True,gap=18)
        page.addLayout(main,1)
        left,right=layout(gap=16),layout(gap=16)
        main.addLayout(left,7)
        main.addLayout(right,3)
        wave=card(left,1)
        row=layout(h=True)
        wave.addLayout(row)
        label(row,'实时波形',19,white,True)
        self.tag=label(row,'演示',12)
        self.tag.setStyleSheet('color:#9c3768;background:#ffe4f0;padding:4px 10px;border-radius:10px;font-size:12px')
        row.addStretch()
        self.rate=label(row,'',13,sub)
        label(row,'  /  12 秒',13,sub)
        self.info=label(wave,'',13,sub)
        self.info.setWordWrap(True)
        self.plot=Plot()
        wave.addWidget(self.plot,1)
        metrics=layout(h=True,gap=20)
        wave.addLayout(metrics)
        self.vals=[]
        for title in ('均方根  ·  2 秒','峰值  ·  12 秒','相对幅度'):
            slot=layout(gap=5)
            metrics.addLayout(slot,1)
            label(slot,title,13,sub)
            self.vals.append(label(slot,'—',24,sky if len(self.vals)==2 else white,True))
        self.level=bar(wave,'#83c8ff')
        config=card(left)
        row=layout(h=True)
        config.addLayout(row)
        label(row,'SeedLink 数据源',17,white,True)
        row.addStretch()
        label(row,'幅值单位为原始计数',12,sub)
        row=layout(h=True,gap=8)
        config.addLayout(row)
        self.fields=[]
        for key,val,weight in [('服务器与端口','127.0.0.1:18000',5),('台网','XX',2),('台站','TEST',2),('通道','EHZ',2),('满格 RMS','1000',3)]:
            col=layout(gap=5)
            row.addLayout(col,weight)
            label(col,key,12,sub)
            e=QLineEdit(val)
            e.setMinimumWidth(55 if weight<5 else 152)
            col.addWidget(e)
            self.fields.append(e)
        row=layout(h=True)
        config.addLayout(row)
        button(row,'演示波形',lambda:self.switch('demo'))
        button(row,'停止波形',lambda:self.switch('off'))
        row.addStretch()
        button(row,'连接 SeedLink',lambda:self.switch('live'),True)
        phone=card(right,1)
        row=layout(h=True)
        phone.addLayout(row)
        label(row,'郊狼 3.0',18,white,True)
        row.addStretch()
        label(row,'DG-LAB',12,sub,True)
        self.status=label(phone,'',13,sky)
        self.status.setWordWrap(True)
        self.qr=PairArea()
        phone.addWidget(self.qr)
        self.qr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.qr.setMinimumSize(244,166)
        self.qr.setStyleSheet('background:#fff6fb;border:1px dashed #efb3cf;border-radius:12px;color:#67516b;font-size:13px')
        phone.setStretchFactor(self.qr,1)
        self.addr=QComboBox()
        phone.addWidget(self.addr)
        self.refresh()
        self.addr.activated.connect(self.network_changed)
        self.compat=QCheckBox('App 4 二维码编码')
        phone.addWidget(self.compat)
        self.connect_btn=button(phone,'生成配对二维码',self.toggle,True)
        self.connect_btn.setStyleSheet('QPushButton#main{background:#ffd2e6;color:#75274f;border-color:#f9bdda} QPushButton#main:hover{background:#ffbeda}')
        channels=card(right)
        label(channels,'通道回读',17,white,True)
        self.readings=[]
        for name,color in [('A',sky),('B',pink)]:
            row=layout(h=True)
            channels.addLayout(row)
            label(row,'通道 '+name,14,color,True)
            row.addStretch()
            self.readings.append((label(row,'—  /  —',16,white,True),bar(channels,'#84caff' if name=='A' else '#ffa9cf')))
        self.note=label(channels,'',12,sub)
        self.note.setWordWrap(True)
        channels.setSpacing(14)
        self.worker=self.server=self.url=None
        self.switch('demo')
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(50)
        self.tick()
        self.resize(1140,790)

    def refresh(self):
        current=self.addr.currentText()
        self.ips=dg.interfaces()
        self.addr.clear()
        self.addr.addItems(list(self.ips)+['刷新网卡列表'])
        if current in self.ips:self.addr.setCurrentText(current)
    def network_changed(self,index):
        if self.addr.currentText() not in self.ips:self.refresh()
    def toggle(self):
        if self.server:
            self.server.stop.set()
            self.server.thread.join(1.5)
            self.server=None
        else:
            self.refresh()
            host=self.addr.currentText()
            if host in self.ips:
                self.server=dg.Monitor(host,self.ips[host],self.compat.isChecked())
                self.server.thread.start()
        for widget in (self.addr,self.compat):widget.setEnabled(not self.server)
        self.connect_btn.setText('断开并关闭监听' if self.server else '生成配对二维码')
        self.phone_update()
    def phone_update(self):
        status,url,values,stamp=self.server.state if self.server else ('局域网未开启' if self.ips else '未找到局域网地址','',None,0)
        self.status.setText(status)
        if self.url!=url or not url:
            self.url=url
            if url:
                im=dg.qr_image(url)
                pic=QImage(im.tobytes(),im.width,im.height,im.width,QImage.Format.Format_Grayscale8).copy()
                self.qr.setPixmap(QPixmap.fromImage(pic))
                self.qr.setToolTip('手机 App → SOCKET 控制 → 连接服务器')
            else:
                self.qr.setToolTip('')
                self.qr.setText('\n\n\n'+('已连接官方 App\n\n等待读数' if status.startswith('App') and not stamp else
                    '已连接官方 App\n\n正在接收通道数据' if stamp else
                    '手机与电脑接入同一局域网\n\n用官方 App 的「SOCKET 控制」\n扫描配对二维码'))
        for i,(v,b) in enumerate(self.readings):
            v.setText(f'{values[i]}  /  {values[i+2]}' if values else '—  /  —')
            b.setValue(min(100,round(values[i]*100/max(1,values[i+2]))) if values else 0)
        self.note.setText('强度 / 上限   ·   '+(f'{max(0,int(time.time()-stamp))} 秒前上报' if stamp else '尚未收到上报'))
    def closeEvent(self,event):
        self.timer.stop()
        if self.server:self.toggle()
        self.switch('off')
        event.accept()
    def switch(self,mode,info='已停止'):
        if self.worker is not None:
            if self.worker.is_alive():
                self.worker.terminate()
            self.worker.join(.4)
            self.q.close()
            self.worker = None
        self.signal = Signal()
        self.mode = mode
        self.last = time.monotonic()
        self.n = 0
        self.message = info
        if mode=='live':
            addr,net,sta,cha = [e.text().strip().upper() for e in self.fields[:4]]
            if not (re.fullmatch(r'[A-Z0-9.-]+(:[0-9]{1,5})?',addr) and re.fullmatch('[A-Z0-9]{1,2}',net) and re.fullmatch('[A-Z0-9]{1,5}',sta) and re.fullmatch('[A-Z0-9]{3}',cha)):
                self.switch('off','请检查服务器、台网、台站和三字符通道')
                return
            self.message = '正在等待首包，若一直无数据请核对地址及通道'
            self.q = mp.Queue(32)
            self.worker = mp.Process(target=receive,args=(self.q,addr.lower(),net,sta,cha),daemon=True)
            self.worker.start()
    def tick(self):
        now = time.monotonic()
        if self.mode=='demo':
            t = np.arange(self.n,self.n+(5 if self.n else 1200))/100
            a = 25+1200*np.exp(-((t%14-5)/1.8)**2)
            self.signal.add(t[0],100,a*(np.sin(24*t)+.4*np.sin(41*t))+np.random.normal(0,15,len(t)))
            self.n += len(t)
            self.message = '合成信号    /    自动缩放    /    悬停查看采样值'
        elif self.mode=='live':
            try:
                for _ in range(32):
                    item = self.q.get_nowait()
                    if isinstance(item,str):
                        self.switch('off',item)
                        break
                    name,start,rate,data = item
                    if self.signal.add(start,rate,data):
                        self.last = now
                        self.message = f'{name}   ·   {rate:g} Hz   ·   数据末端 '+time.strftime('%Y-%m-%d %H:%M:%S',time.localtime(self.signal.end))
            except queue.Empty:
                if not self.worker.is_alive():
                    self.switch('off','接收进程已退出')
            except Exception as error:
                self.switch('off',str(error))
        stale = self.mode=="live" and now-self.last>15
        self.clock.setText(time.strftime('%H:%M:%S'))
        self.phone_update()
        self.tag.setText('断流' if stale else {'live':'SeedLink','demo':'演示','off':'停止'}[self.mode])
        self.info.setText(('超过 15 秒无新数据  ·  ' if stale else '')+self.message[:90])
        self.rate.setText(f'{self.signal.rate:g} Hz' if self.signal.rate else '')
        try:
            ref=float(self.fields[-1].text())
            if not 1e-10<ref<1e15: raise ValueError
        except ValueError:
            self.info.setText('满格 RMS 需要有效的正数')
            ref=None
        texts=['—']*3
        pct=0
        self.plot.data=None
        if self.signal.samples and not stale:
            x,rms,pct=self.signal.read(ref or 1)
            if not ref:pct=0
            self.plot.data=x
            self.plot.capacity=self.signal.samples.maxlen
            texts=[f'{rms:,.1f}',f'{np.max(abs(x)):,.1f}',f'{pct} %' if ref else '—']
        for v,text in zip(self.vals,texts):v.setText(text)
        self.level.setValue(pct)
        self.plot.update()

if __name__=='__main__':
    mp.freeze_support()
    app=QApplication([])
    app.setStyle('Fusion')
    app.setStyleSheet(style)
    win=Window()
    win.show()
    app.exec()
