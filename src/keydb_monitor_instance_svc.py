import argparse
import configparser
import logging
import time
from keydb import KeyDB
import requests
import threading
import binascii
import redis

class KeyDBMonitor:
    def __init__(self, cfg: configparser, instance:str, monitor_endpoint:str):
        self.cfg = cfg
        logging.basicConfig(format=self.cfg['LOGGING']['format'], level=getattr(logging,self.cfg['LOGGING']['level']), datefmt="%H:%M:%S")
        logging.info('Starting configuration')
        self.numOps=0
        self.keys=self._getInstanceKeysDistribution(instance=instance)
        self.slotOps={}

        x = threading.Thread(target=self._sendPostRequest, args=(monitor_endpoint, instance,))
        x.start()
        
        self.subcribeToChanges(instance=instance)
        
    '''
    Function to get all keys slots distribution before starting the monitor process
    '''
    def _getInstanceKeysDistribution(self, instance:str):
        keys={}
        db_conn = KeyDB(host=instance.split(":")[0], port=int(instance.split(":")[1]), password=None, decode_responses=True)
        for key in db_conn.keys('*'):
            crc_result = binascii.crc_hqx(key.encode('utf-8'), 0)
            slot = crc_result % 16384
            keys[key] = slot
        logging.info('Ready to start the subscription')
        return keys

    def subcribeToChanges(self, instance, db_conn=None, pubsub=None):
        try:
            if db_conn is None and pubsub is None:
                logging.info('KeyDB instance: '+instance)
                db_conn = KeyDB(host=instance.split(":")[0], port=int(instance.split(":")[1]), password=None, decode_responses=True)
                logging.info('Setting notify configuration: '+str(db_conn.config_set('notify-keyspace-events', 'KEA')))
                pubsub = db_conn.pubsub(ignore_subscribe_messages=True)
            pubsub.psubscribe("__keyspace@*__:*")
            for message in pubsub.listen():
                self._handle_operation(message['data'], message['channel'].split(':')[1])
        except:
            logging.debug('F: ' + instance)
            self.subcribeToChanges(instance, db_conn, pubsub)    

    '''
    handle_operation
    Each time a change in the instance is detected the information is processed
    '''
    def _handle_operation(self, op: str, key: str): 

        if key not in self.keys: 
            crc_result = binascii.crc_hqx(key.encode('utf-8'), 0)
            slot = crc_result % 16384
            self.keys[key] = slot

        if self.keys[key] not in self.slotOps:
                 self.slotOps[self.keys[key]]={'set':0,'get':0}

        self.numOps+=1
        #print(str(self.keys[key])+" "+op+" "+str(self.slotOps[self.keys[key]][op]))
        try:
            self.slotOps[self.keys[key]][op]+=1
        except KeyError:
            logging.error("The slot: "+self.keys[key]+" for op "+op+" is not available")

    def _sendPostRequest(self, monitor_service_endpoint: str, instance:str):
        while True:
            auxSlots=self.slotOps
            self.slotOps={}
            r = requests.post(monitor_service_endpoint+'/'+self.cfg['MONITOR']['path'], json={"instance": instance, "slots": auxSlots})
            if r.status_code != 201:
                logging.error('Error: Monitor master services is not running as expected.')
            time.sleep(30)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='keydb_monitor')
    parser.add_argument('-i', '--instance', type=str, required=True, dest='instance',
                        help='KeyDB instance to monitor. ip:port')
    parser.add_argument('-s', '--monitor_service_endpoint', type=str, required=True, dest='monitor_service_endpoint',
                        help='KeyDB monitor service endpoint. http://ip:port')

    args = parser.parse_args()

    cfg = configparser.ConfigParser()
    cfg.read('../conf/cfg.ini')
    monitor = KeyDBMonitor(cfg=cfg, instance=args.instance, monitor_endpoint=args.monitor_service_endpoint)