"""Verify request URI and Docker DNS refresh without touching the real API or data."""
import json,subprocess,time,uuid
prefix='geoinfo-proxy-'+uuid.uuid4().hex[:8];network=prefix+'-net';names=[]
def docker(*args):return subprocess.check_output(['docker',*args],text=True,stderr=subprocess.STDOUT).strip()
def run(name,image,*command,alias=None,ip=None):
    args=['run','--rm','-d','--network',network,'--name',name]
    if alias:args+=['--network-alias',alias]
    if ip:args+=['--ip',ip]
    docker(*args,image,*command);names.append(name)
def backend(name,value):
    code='from http.server import BaseHTTPRequestHandler,HTTPServer\nclass H(BaseHTTPRequestHandler):\n def do_GET(self):\n  self.send_response(200);self.end_headers();self.wfile.write(('+repr(value+' ')+"+self.path).encode())\nHTTPServer(('0.0.0.0',8000),H).serve_forever()"
    run(name,'geoinsight-api','python','-c',code,alias='api')
def address(name):return next(iter(json.loads(docker('inspect',name))[0]['NetworkSettings']['Networks'].values()))['IPAddress']
def request():return docker('exec',prefix+'-web','wget','-qO-','-T','10','http://127.0.0.1/api/health?check=1')
try:
    docker('network','create',network);backend(prefix+'-a','old');run(prefix+'-web','geoinsight-web')
    for attempt in range(10):
        try:
            if request()=='old /api/health?check=1':break
        except subprocess.CalledProcessError:pass
        time.sleep(.5)
    else:raise AssertionError('初始代理请求失败')
    old=address(prefix+'-a');docker('stop',prefix+'-a')
    run(prefix+'-reserve','geoinsight-api','python','-c','import time;time.sleep(60)',ip=old)
    backend(prefix+'-b','new');assert address(prefix+'-b')!=old
    time.sleep(6)
    assert request()=='new /api/health?check=1','代理未在后端地址变化后重新解析'
    print('PASS: original URI/query preserved; API IP changed; proxy resolved the new address.')
finally:
    for name in reversed(names):subprocess.run(['docker','stop',name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    subprocess.run(['docker','network','rm',network],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
