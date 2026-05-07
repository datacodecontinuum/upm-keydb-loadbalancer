import argparse
import configparser
import logging
import time
from keydb import KeyDB
from prometheus_client import start_http_server, Counter

REQUESTS = Counter('keydb_load_balancer_slot_ops_total', 
                   'Number of operations performed by the slot',
                   labelnames=['keydb_instance', 'slot', 'operation'])      
KEYS = Counter('keydb_load_balancer_slot_num_keys_total', 
                   'Number of keys hosted by the slot',
                   labelnames=['keydb_instance', 'slot'])    


class KeyDBMonitor:
    def __init__(self, cfg: configparser, instance:str, portExporter:int):
        self.cfg = cfg
        logging.basicConfig(format=self.cfg['LOGGING']['format'], level=logging.INFO, datefmt="%H:%M:%S")
        start_http_server(portExporter)

        self.keys = {}  #key - slot
        self.numOps=0
        
        self.subcribeToChanges(instance=instance)

    def subcribeToChanges(self, instance, db_conn=None, pubsub=None):
        try:
            if db_conn is None and pubsub is None:
                logging.info('KeyDB instance: '+instance)
                db_conn = KeyDB(host=instance.split(":")[0], port=int(instance.split(":")[1]), password=None, decode_responses=True)
                logging.info('Setting notify configuration: '+str(db_conn.config_set('notify-keyspace-events', 'KEA')))
                pubsub = db_conn.pubsub(ignore_subscribe_messages=True)
            pubsub.psubscribe("__keyspace@*__:*")
            for message in pubsub.listen():
                self.handle_operation(db_conn, message['data'], message['channel'].split(':')[1], instance)
        except: # redis.exceptions.ConnectionError
            logging.info('F: ' + instance)
            logging.info(str(self.numOps))
            self.subcribeToChanges(instance, db_conn, pubsub)   

    '''
    handle_operation
    Each time a change in the instance is detected the information is processed
    '''
    def handle_operation(self, db, op: str, key: str, instance:str): 
        if key not in self.keys: 
            slot_info = int(db.cluster('KEYSLOT', key))
            self.keys[key] = slot_info
            KEYS.labels(instance, self.keys[key]).inc()

        self.numOps+=1
        REQUESTS.labels(instance, self.keys[key], op).inc()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='keydb_monitor')
    parser.add_argument('-i', '--instance', type=str, required=True, dest='instance',
                        help='KeyDB instance to monitor. ip:port')
    parser.add_argument('-p', '--port', type=int, required=True,
                        dest='port', help='Port to export metrics')
    args = parser.parse_args()
    print(args.instance)
    print(args.port)

    cfg = configparser.ConfigParser()
    cfg.read('../conf/cfg.ini')
    monitor = KeyDBMonitor(cfg=cfg, instance=args.instance, portExporter=args.port)