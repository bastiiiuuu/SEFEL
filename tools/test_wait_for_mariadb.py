import socket, subprocess, tempfile, threading, time, unittest
from pathlib import Path
SCRIPT=Path(__file__).with_name('wait-for-mariadb.ps1')
EXE=r'C:\Windows\System32\cmd.exe'
def run(port, timeout=5):
 return subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-File',str(SCRIPT),'-Executable',EXE,'-Arguments','/d /c exit 7','-DatabasePort',str(port),'-WaitSeconds',str(timeout),'-RetrySeconds','1'],capture_output=True,text=True,timeout=15)
def port_number():
 with socket.socket() as s:
  s.bind(('127.0.0.1',0)); return s.getsockname()[1]
class StartupTests(unittest.TestCase):
 def test_waits_for_loopback_then_preserves_process_exit(self):
  port=port_number()
  def listen():
   time.sleep(1.5)
   with socket.socket() as s:
    s.bind(('127.0.0.1',port)); s.listen(); s.settimeout(8)
    conn,_=s.accept();time.sleep(2);conn.close()
  t=threading.Thread(target=listen);t.start()
  try: result=run(port)
  finally:t.join()
  self.assertEqual(result.returncode,7,result.stderr)
 def test_fails_without_launch_when_database_is_unavailable(self):
  result=run(port_number(),1)
  self.assertEqual(result.returncode,1)
  self.assertIn('loopback', result.stderr)
if __name__=='__main__': unittest.main()

