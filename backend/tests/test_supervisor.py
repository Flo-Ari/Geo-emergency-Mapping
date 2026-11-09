import subprocess,sys,time
import pytest
from geofetch.supervisor import lines

def test_silent_child_is_terminated_instead_of_hanging_forever():
    process=subprocess.Popen([sys.executable,'-u','-c','import time;time.sleep(10)'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,start_new_session=True)
    start=time.monotonic()
    with pytest.raises(TimeoutError,match='无响应'):list(lines(process,lambda idle:None,stall_seconds=.1,total_seconds=5))
    assert time.monotonic()-start<3 and process.poll() is not None
    process.stdout.close()

def test_structured_output_reaches_supervisor_before_exit():
    process=subprocess.Popen([sys.executable,'-u','-c','print("progress:1");print("progress:2")'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,start_new_session=True)
    assert list(lines(process,lambda idle:None,stall_seconds=5))==['progress:1\n','progress:2\n']
    assert process.wait(timeout=2)==0
    process.stdout.close()
