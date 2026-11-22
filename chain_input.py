#!/usr/bin/env python3
"""M5Chain UART input bridge. Protocol: https://github.com/m5stack/M5Chain (MIT)."""
import argparse,fcntl,json,os,select,struct,termios,time,signal,logging

HEADER=b'\xaa\x55';TAIL=b'\x55\xaa'
def packet(device,command,data=b''):
    body=bytes([device,command])+data
    return HEADER+struct.pack('<H',len(body)+1)+body+bytes([sum(body)&255])+TAIL
class Parser:
    def __init__(self):self.buffer=bytearray()
    def feed(self,data):
        self.buffer.extend(data);result=[]
        while len(self.buffer)>=2:
            if self.buffer[:2]!=HEADER:del self.buffer[0];continue
            if len(self.buffer)<4:break
            size=struct.unpack_from('<H',self.buffer,2)[0]+6
            if not 9<=size<=4096:del self.buffer[0];continue
            if len(self.buffer)<size:break
            raw=bytes(self.buffer[:size])
            if raw[-2:]!=TAIL or sum(raw[4:-3])&255!=raw[-3]:del self.buffer[0];continue
            result.append((raw[4],raw[5],raw[6:-3]));del self.buffer[:size]
        return result
class Chain:
    def __init__(self,path):
        self.fd=os.open(path,os.O_RDWR|os.O_NOCTTY|os.O_NONBLOCK)
        try:
            fcntl.flock(self.fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            self.old=termios.tcgetattr(self.fd);attrs=termios.tcgetattr(self.fd)
            attrs[0]=0;attrs[1]=0;attrs[2]=termios.CS8|termios.CREAD|termios.CLOCAL;attrs[3]=0
            attrs[4]=attrs[5]=termios.B115200;attrs[6][termios.VMIN]=0;attrs[6][termios.VTIME]=0
            termios.tcsetattr(self.fd,termios.TCSANOW,attrs);termios.tcflush(self.fd,termios.TCIOFLUSH)
            self.parser=Parser()
        except BaseException:os.close(self.fd);raise
    def close(self):
        termios.tcsetattr(self.fd,termios.TCSANOW,self.old);os.close(self.fd)
    def request(self,device,command,data=b'',timeout=.15):
        os.write(self.fd,packet(device,command,data));end=time.monotonic()+timeout
        while time.monotonic()<end:
            if select.select([self.fd],[],[],max(0,end-time.monotonic()))[0]:
                try:raw=os.read(self.fd,4096)
                except BlockingIOError:continue
                for ident,cmd,payload in self.parser.feed(raw):
                    if ident==device and cmd==command:return payload
        self.parser=Parser()
        termios.tcflush(self.fd,termios.TCIFLUSH)
        raise TimeoutError(f'No response: device={device}, command={command:#x}')
    def devices(self):
        self.request(255,253,timeout=.5)
        count=self.request(255,254,b'\0',.6)
        if len(count)!=1 or not 1<=count[0]<=64:raise ValueError('Invalid device count')
        result=[]
        for ident in range(1,count[0]+1):
            raw=self.request(ident,251)
            if len(raw)!=2:raise ValueError('Invalid device type')
            result.append((ident,int.from_bytes(raw,'little')))
        return result

def probe(chain):
    devices=chain.devices();result=[]
    for ident,kind in devices:
        entry={'id':ident,'type':kind,'name':{3:'Chain Key',4:'Chain Joystick',6:'Chain Bus'}.get(kind,'Other')}
        if kind==4:entry['xy']=list(struct.unpack('bb',chain.request(ident,0x35)))
        if kind in (3,4):entry['button']=list(chain.request(ident,0xe1))
        result.append(entry)
    print(json.dumps(result),flush=True)

KEYS={'UP':103,'DOWN':108,'LEFT':105,'RIGHT':106,'ENTER':28,'ESC':1}
def direction(x,y,current=None,threshold=45,release=25):
    magnitude=max(abs(x),abs(y))
    if magnitude<release:return None
    if magnitude<threshold:return current
    if abs(x)>=abs(y):return 'RIGHT' if x>0 else 'LEFT'
    return 'DOWN' if y>0 else 'UP'

class Keyboard:
    def __init__(self,path):
        self.fd=os.open(path,os.O_WRONLY|os.O_NONBLOCK|os.O_CLOEXEC);self.held=set();self.since={};self.repeat={}
        capabilities=fcntl.ioctl(self.fd,0x80084520,bytes(8))
        self.kernel_repeat=bool(int.from_bytes(capabilities,'little')&(1<<20))
    def emit(self,name,value):
        os.write(self.fd,struct.pack('llHHi',0,0,1,KEYS[name],value)+struct.pack('llHHi',0,0,0,0,0))
    def update(self,wanted):
        now=time.monotonic()
        for name in self.held-wanted:self.emit(name,0);self.since.pop(name,None);self.repeat.pop(name,None)
        for name in wanted-self.held:
            self.emit(name,1);self.since[name]=now;self.repeat[name]=now+.45
            logging.info('key %s',name)
        if not self.kernel_repeat:
            for name in wanted&self.held:
                if now>=self.repeat[name]:self.emit(name,2);self.repeat[name]=now+.14
        self.held=set(wanted)
    def close(self):
        self.update(set());os.close(self.fd)

def run(chain,args):
    with open(args.config) as f:config=json.load(f)
    keyboard=Keyboard(config.get('keyboard','/dev/input/by-path/platform-3f804000.i2c-event'))
    active=True
    def stop(*_):
        nonlocal active
        active=False
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    current=None;layout=None;next_discovery=0;next_heartbeat=0
    try:
        while active:
            try:
                if layout is None:
                    if time.monotonic()<next_discovery:time.sleep(.1);continue
                    devices=chain.devices()
                    sticks=[ident for ident,kind in devices if kind==4]
                    buttons=[ident for ident,kind in devices if kind==3]
                    if len(sticks)!=1 or len(buttons)<2:raise ValueError('Need one Chain Joystick and two Chain Keys')
                    layout=(sticks[0],config.get('enter_id',buttons[0]),config.get('esc_id',buttons[1]))
                    if layout[1]==layout[2] or any(i not in buttons for i in layout[1:]):raise ValueError('Invalid button IDs')
                    logging.info('Joystick=%d Enter=%d Esc=%d',*layout)
                if time.monotonic()>=next_heartbeat:
                    chain.request(255,253,timeout=.3);next_heartbeat=time.monotonic()+1
                x,y=struct.unpack('bb',chain.request(layout[0],0x35))
                if config.get('invert_x',False):x=-x
                if config.get('invert_y',False):y=-y
                current=direction(x,y,current)
                wanted={current} if current else set()
                for ident,key in [(layout[1],'ENTER'),(layout[2],'ESC')]:
                    value=chain.request(ident,0xe1)
                    if len(value)!=1 or value[0] not in (0,1):raise ValueError('Invalid button data')
                    if value[0]:wanted.add(key)
                keyboard.update(wanted);time.sleep(.075)
            except (TimeoutError,ValueError) as error:
                keyboard.update(set());current=None;layout=None;next_discovery=time.monotonic()+2
                logging.warning('%s; retrying',error)
    finally:keyboard.close()

def main():
    p=argparse.ArgumentParser();p.add_argument('--port',default='/dev/serial0');p.add_argument('--probe',action='store_true')
    p.add_argument('--run',action='store_true');p.add_argument('--config',default=str(os.path.expanduser('~/.config/chain-input.json')))
    args=p.parse_args();logging.basicConfig(level=logging.INFO,format='%(levelname)s %(message)s')
    chain=Chain(args.port)
    try:
        if args.run:run(chain,args)
        else:probe(chain)
    finally:chain.close()
if __name__=='__main__':main()
