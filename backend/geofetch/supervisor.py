"""Drain child output without blocking the job thread forever on readline()."""
import os,queue,signal,threading,time

def terminate(process):
    if process.poll() is not None:return
    try:
        if os.name=='posix':os.killpg(process.pid,signal.SIGTERM)
        else:process.terminate()
    except ProcessLookupError:return
    try:process.wait(timeout=3)
    except __import__('subprocess').TimeoutExpired:
        if os.name=='posix':os.killpg(process.pid,signal.SIGKILL)
        else:process.kill()
        process.wait(timeout=3)

def lines(process,on_heartbeat,stall_seconds=300,total_seconds=3600):
    messages=queue.Queue(maxsize=1000)
    def reader():
        try:
            for line in process.stdout:messages.put(line)
        finally:messages.put(None)
    threading.Thread(target=reader,daemon=True,name='geofetch-output').start()
    started=last=time.monotonic()
    try:
        while True:
            try:item=messages.get(timeout=min(5,stall_seconds))
            except queue.Empty:
                now=time.monotonic()
                if now-started>total_seconds:raise TimeoutError('任务超过最长执行时间，可取消后重试；已下载缓存保留')
                if now-last>stall_seconds:raise TimeoutError('数据源长时间无响应，已终止本次获取；可重试并复用缓存')
                on_heartbeat(round(now-last));continue
            if item is None:break
            if time.monotonic()-started>total_seconds:raise TimeoutError('任务超过最长执行时间')
            last=time.monotonic();yield item
    except BaseException:
        terminate(process);raise
