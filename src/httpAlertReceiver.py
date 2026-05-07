import json
from http.server import BaseHTTPRequestHandler
from http.server import HTTPServer

import configparser
from load_balancer import Loadbalancer

balancer = None

class LogHandler(BaseHTTPRequestHandler):

    
    def do_POST(self):
        result="This is a test"
        length = int(self.headers['Content-Length'])
        data = json.loads(self.rfile.read(length).decode('utf-8'))
        for alert in data["alerts"]:
            print(alert)
        result=balancer.balancer()
        print(result)
        message = bytes(result, 'utf8')
        if 'Error' in result:
            self.send_response(500)
        else:
            self.send_response(200)
        self.end_headers()
        self.send_header('Content-type','text/plain; charset=utf-8')
        self.send_header('Content-length', str(len(message)))
        self.end_headers()
        self.wfile.write(message)
        return
        

    def do_GET(self):
        self.send_response(200)
        message = bytes("I'm running :)", 'utf8')
        self.send_header('Content-type','text/plain; charset=utf-8')
        self.send_header('Content-length', str(len(message)))
        self.end_headers()
        self.wfile.write(message)
        return

if __name__ == '__main__':
   cfg = configparser.ConfigParser()
   cfg.read('../conf/cfg.ini')
   balancer = Loadbalancer(cfg)

   httpd = HTTPServer(('', 5001), LogHandler)
   httpd.serve_forever()


