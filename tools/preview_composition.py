"""Loopback-only editable composition preview with byte-range media seeking."""
import argparse,functools,re,shutil
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path

class PreviewHandler(SimpleHTTPRequestHandler):
 def send_head(self):
  self.remaining=None
  target=Path(self.translate_path(self.path)).resolve()
  if not target.is_relative_to(Path(self.directory).resolve()):self.send_error(403);return None
  if not target.is_file():return super().send_head()
  try:file=target.open('rb')
  except OSError:self.send_error(404);return None
  size=target.stat().st_size;start,end=0,size-1;partial=False
  request=self.headers.get('Range')
  if request:
   match=re.fullmatch(r'bytes=(\d*)-(\d*)',request.strip())
   if not match or not any(match.groups()):file.close();self.send_error(416);return None
   a,b=match.groups()
   if a:start=int(a);end=min(int(b),size-1) if b else size-1
   else:start=max(0,size-int(b));end=size-1
   if start>=size or end<start:
    file.close();self.send_response(416);self.send_header('Content-Range',f'bytes */{size}');self.end_headers();return None
   partial=True
  length=max(0,end-start+1);self.send_response(206 if partial else 200)
  self.send_header('Content-Type',self.guess_type(str(target)));self.send_header('Accept-Ranges','bytes');self.send_header('Content-Length',str(length))
  if partial:self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
  self.end_headers();file.seek(start);self.remaining=length;return file
 def copyfile(self,source,outputfile):
  if self.remaining is None:return shutil.copyfileobj(source,outputfile)
  try:
   while self.remaining>0:
    data=source.read(min(1024*1024,self.remaining))
    if not data:break
    outputfile.write(data);self.remaining-=len(data)
  except (BrokenPipeError,ConnectionResetError):pass

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder');p.add_argument('--port',type=int,default=3031);a=p.parse_args()
 folder=Path(a.folder).resolve()
 if not (folder/'index.html').is_file():raise ValueError('Missing compiled composition')
 handler=functools.partial(PreviewHandler,directory=str(folder))
 server=ThreadingHTTPServer(('127.0.0.1',a.port),handler)
 print(f'Preview: http://127.0.0.1:{a.port}/review.html',flush=True)
 try:server.serve_forever()
 except KeyboardInterrupt:pass
 finally:server.server_close()
if __name__=='__main__':main()
