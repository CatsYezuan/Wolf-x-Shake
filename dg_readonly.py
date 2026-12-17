"""DG-LAB Socket Control V3. Outbound frames are limited to pairing and heartbeat."""
import asyncio
import ipaddress
import json
import re
import socket
import threading
import time


from urllib.parse import quote
from uuid import uuid4

import cv2
import psutil
from PIL import Image
from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed


def interfaces():
    stats = psutil.net_if_stats()
    result = {}
    for name, items in psutil.net_if_addrs().items():
        if name in stats and not stats[name].isup:
            continue
        for item in items:
            if item.family != socket.AF_INET or not item.netmask:
                continue
            addr = ipaddress.ip_interface(f'{item.address}/{item.netmask}')
            if addr.ip.is_private and not (addr.ip.is_loopback or addr.ip.is_link_local):
                result[item.address] = addr.network
    return result


def qr_image(url):
    raw = cv2.QRCodeEncoder_create().encode(url)
    raw = cv2.copyMakeBorder(raw, 3,3,3,3,cv2.BORDER_CONSTANT,value=255)
    return Image.fromarray(raw).resize((len(raw)*4,)*2,Image.Resampling.NEAREST)


def report(text):
    if not isinstance(text,str) or not re.fullmatch(r'strength-[0-9]{1,3}(?:\+[0-9]{1,3}){3}',text):
        return None
    values = tuple(map(int,text[9:].split('+')))
    return values if max(values)<=200 else None


class Monitor:
    def __init__(self, host, network, encoded=False, port=9999):
        self.host, self.network, self.port = host,network,port
        self.encoded = encoded
        self.stop = threading.Event()
        self.state = ('正在启动…','',None,0)
        self.peer = None
        self.thread = threading.Thread(target=self.run,daemon=True)

    def reset(self):
        self.token = str(uuid4())
        url = f'ws://{self.host}:{self.port}/{self.token}'
        self.state = ('等待手机扫码','https://www.dungeon-lab.com/app-download.php#DGLAB-SOCKET#'+
                      (quote(url,safe='') if self.encoded else url),None,0)

    def run(self):
        try:
            asyncio.run(self.listen())
        except Exception as exc:
            self.state = ('启动失败  '+str(exc),'',None,0)

    async def listen(self):
        async with serve(self.accept,self.host,self.port,origins=[None],compression=None,
                         ping_interval=8,ping_timeout=6,close_timeout=1,open_timeout=5,max_size=4096) as server:
            self.port = server.sockets[0].getsockname()[1]
            self.reset()
            while not self.stop.is_set():
                await asyncio.sleep(.1)

    async def accept(self,ws):
        if ipaddress.ip_address(ws.remote_address[0]) not in self.network or self.peer:
            return
        phone = str(uuid4())
        code = self.token
        def packet(kind,cid,tid,msg):
            return json.dumps(dict(type=kind,clientId=cid,targetId=tid,message=msg))
        try:
            await ws.send(packet('bind',phone,'','targetId'))
            data = json.loads(await asyncio.wait_for(ws.recv(),10))
            if (not isinstance(data,dict) or data.get('type')!='bind' or data.get('clientId')!=code
                or data.get('targetId')!=phone or self.token!=code or self.peer or self.stop.is_set()):
                return
            self.peer = ws
            await ws.send(packet('bind',code,phone,'200'))
            status = 'App 已配对  ·  '+ws.remote_address[0]
            self.state = (status,'',None,0)
            due = time.monotonic()+60
            while not self.stop.is_set():
                if time.monotonic()>=due:
                    await ws.send(packet('heartbeat',phone,code,'200'))
                    due = time.monotonic()+60
                try:
                    data = json.loads(await asyncio.wait_for(ws.recv(),max(.1,due-time.monotonic())))
                except asyncio.TimeoutError:
                    continue
                if not isinstance(data,dict) or data.get('clientId')!=code or data.get('targetId')!=phone:
                    continue
                if data.get('type')=='break':
                    return
                values = report(data.get('message'))
                if values:
                    self.state = (status,'',values,time.time())
        except (ConnectionClosed,asyncio.TimeoutError,ValueError,RecursionError):
            pass
        finally:
            if self.peer is ws:
                self.peer = None
                self.reset()
