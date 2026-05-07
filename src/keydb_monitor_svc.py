import json
from http.server import BaseHTTPRequestHandler
from http.server import HTTPServer
import pandas as pd

import configparser
dfInstances={}

class LogHandler(BaseHTTPRequestHandler):

    def do_POST(self):
        if self.path=='/metrics':
            length = int(self.headers['Content-Length'])
            data = json.loads(self.rfile.read(length).decode('utf-8'))
            print(data["instance"])
            dataF={}
            for slot in data["slots"]:
                dataF[slot]=[data["slots"][slot]['set'], data["slots"][slot]['get'], data["slots"][slot]['set']+data["slots"][slot]['get']]
            dfInstances[data['instance']]=pd.DataFrame(dataF, index=['set','get','total'])
            print(dfInstances)
            self.send_response(201)
            message=bytes("OK", 'utf8')
            self.end_headers()
            self.send_header('Content-type','text/plain; charset=utf-8')
            self.send_header('Content-length', str(len(message)))
            self.end_headers()
            self.wfile.write(message)
        else:
            self.send_response(400)
            message = bytes("Bad request", 'utf8')
            self.send_header('Content-type','text/plain; charset=utf-8')
            self.send_header('Content-length', str(len(message)))
            self.end_headers()
            self.wfile.write(message)
        return
        

    def do_GET(self):
        print(self.path)
        if self.path=="/":
            self.send_response(200)
            message = bytes("I'm running :)", 'utf8')
        elif self.path=='/metrics':
            self.send_response(200)
            response={}
            for instance in dfInstances:
                response[instance]={}
                for slot in dfInstances[instance]:
                    response[instance][slot]={'set': int(dfInstances[instance][slot]['set']), 'get': int(dfInstances[instance][slot]['get']), 'total': int(dfInstances[instance][slot]['total'])}
            message = bytes(json.dumps(response), 'utf8')
        elif self.path.startswith('/metrics?'):
            if 'instance=' in self.path:
                queryParams=self.path.split('?')[1].split("&")
                print(queryParams)
                if len(queryParams)==1:
                    instance=queryParams[0].split("=")[1]
                    response={instance:{}}
                    if instance not in dfInstances:
                        self.send_response(404)
                        message = bytes("The requested instance doesn't exist.", 'utf8')
                    else:    
                        self.send_response(200)
                        for slot in dfInstances[instance]:
                            response[instance][slot]={'set': int(dfInstances[instance][slot]['set']), 'get': int(dfInstances[instance][slot]['get']), 'total': int(dfInstances[instance][slot]['total'])}
                        message = bytes(json.dumps(response), 'utf8')
                else:
                    instance=""
                    query=""
                    for queryParam in queryParams:
                        print(queryParam)
                        if 'instance' in queryParam:
                            instance=queryParam.split("=")[1]
                        elif 'max' in queryParam or 'min' in queryParam:
                            query=queryParam
                        else:
                            self.send_response(500)
                            message = bytes("The requested query is not supported. Only [max and min] are supported", 'utf8')
                    if 'max' in query:
                        field=self.path.split('max=')[1]
                        print(field)
                        if field not in ['set', 'get', 'total']:
                            self.send_response(500)
                            message = bytes("The requested field doesn't exist. Only [set, get, total] fields are supported", 'utf8')
                        else:   
                            response={}
                            slot, nops=self._findMax(field, instance)
                            response={'slot': slot, 'nOps': nops}
                            self.send_response(200)
                            message = bytes(json.dumps(response), 'utf8')
                    elif 'min' in query:
                        field=self.path.split('min=')[1]
                        print(field)
                        if field not in ['set', 'get', 'total']:
                            self.send_response(500)
                            message = bytes("The requested field doesn't exist. Only [set, get, total] fields are supported", 'utf8')
                        else:   
                            response={}
                            slot, nops=self._findMin(field, instance)
                            response={'slot': slot, 'nOps': nops}
                            self.send_response(200)
                            message = bytes(json.dumps(response), 'utf8')
                    else:
                        self.send_response(500)
                        message = bytes("The requested field doesn't exist. Only [set, get, total] fields are supported", 'utf8')
            else:
                if 'max' in self.path:
                    field=self.path.split('max=')[1]
                    print(field)
                    if field not in ['set', 'get', 'total']:
                        self.send_response(500)
                        message = bytes("The requested field doesn't exist. Only [set, get, total] fields are supported", 'utf8')
                    else:   
                        response={}
                        for instance in dfInstances:
                            slot, nops=self._findMax(field, instance)
                            response[instance]={'slot': slot, 'nOps': nops}
                        self.send_response(200)
                        message = bytes(json.dumps(response), 'utf8')
                elif 'min' in self.path:
                    field=self.path.split('min=')[1]
                    print(field)
                    if field not in ['set', 'get', 'total']:
                        self.send_response(500)
                        message = bytes("The requested field doesn't exist. Only [set, get, total] fields are supported", 'utf8')
                    else:   
                        response={}
                        for instance in dfInstances:
                            slot, nops=self._findMin(field, instance)
                            response[instance]={'slot': slot, 'nOps': nops}
                        self.send_response(200)
                        message = bytes(json.dumps(response), 'utf8')
                else:
                    self.send_response(500)
                    message = bytes("The requested field doesn't exist. Only [set, get, total] fields are supported", 'utf8')
        else:
            self.send_response(400)
            message = bytes("Bad request", 'utf8')
        self.send_header('Content-type','text/plain; charset=utf-8')
        self.send_header('Content-length', str(len(message)))
        self.end_headers()
        self.wfile.write(message)
        return
    
    def _findMax(self, field: str, instance:str):
        nops=0
        slot=0
        for s in dfInstances[instance]:
            if int(dfInstances[instance][s][field])>nops:
                nops=int(dfInstances[instance][s][field])
                slot=s
        return slot, nops
    
    def _findMin(self, field: str, instance:str):
        nops=-1
        slot=0
        for s in dfInstances[instance]:
            if nops==-1 or int(dfInstances[instance][s][field])<nops:
                nops=int(dfInstances[instance][s][field])
                slot=s
        return slot, nops

if __name__ == '__main__':
   cfg = configparser.ConfigParser()
   cfg.read('../conf/cfg.ini')

   httpd = HTTPServer(('', int(cfg['MONITOR']['monitor_port'])), LogHandler)
   httpd.serve_forever()


