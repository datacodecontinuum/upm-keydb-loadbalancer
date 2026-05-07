import argparse
import configparser
import numpy as np
import time
import random
import threading
import logging
import sys
from datetime import datetime
# from redis.asyncio.cluster import RedisCluster, ClusterNode 
from redis.cluster import RedisCluster, ClusterNode 
from keydb import KeyDB
import pandas as pd
import asyncio
import binascii
from multiprocessing import Process, Manager, Value, Array, Queue
import ctypes

class LoadGenerator:    
    def __init__(self, cfg: configparser, instance:str, cluster:bool, size:int, distribution: list, n_ops:int) :
        start_eva = time.time()
        
        self.cfg=cfg
        self.instance=instance
        self.cluster = cluster

        self.nclient_zipfian = int(distribution[0])
        self.nclient_zipfian_inv = int(distribution[2])
        self.nclient_uniform = int(distribution[2])
        self.nops_client = n_ops #int(sys.argv[3])
        self.datasize=size
        self.runtime = 700 #sys.argv[6] # time in seconds

        logging.basicConfig(format=self.cfg['LOGGING']['format'], level=getattr(logging,self.cfg['LOAD_GENERATOR']['logging_level']), datefmt="%H:%M:%S")
        logging.info("------Load Generator-----")

        self.nclient = self.nclient_uniform + self.nclient_zipfian + self.nclient_zipfian_inv
        self.slots = {}
   
        self._getSlots()
        self.value = 'a'*self.datasize

        shared_finish_process = Value('i', 0)
        process_start_times = Queue()
        process_end_times = Queue()

        processes = []

        clusterNodes = None
        if self.cluster:
            clusterNodes = self._getClusterNodes()

        logging.debug("Ready to start")
        for i in range(self.nclient):
            if i < self.nclient_zipfian:
                process = Process(target=self.loadGenerator, args=(clusterNodes, i, shared_finish_process, process_start_times, process_end_times, 0))
            elif i < (self.nclient_zipfian + self.nclient_zipfian_inv):
                process = Process(target=self.loadGenerator, args=(clusterNodes, i, shared_finish_process, process_start_times, process_end_times, 1))
            else:
                process = Process(target=self.loadGenerator, args=(clusterNodes, i, shared_finish_process, process_start_times, process_end_times, 2))
            processes.append(process)
            process.start()
        
        lastNumberOfClients=0
        logging.debug('wait '+ str(self.nclient))
        while shared_finish_process.value != self.nclient:
            if lastNumberOfClients!=shared_finish_process.value:
                logging.info('Number of finished clients: '+str(shared_finish_process.value)+"/"+str(self.nclient))
                lastNumberOfClients=shared_finish_process.value
            time.sleep(5)

        for i in range(self.nclient):
            processes[i].terminate()

        logging.info('--END--')        
        return

    def _getSlots(self):
        for i in range(0 , 10000000):
            key_name = 'memtier-'+str(i)
            crc_result = binascii.crc_hqx(key_name.encode('utf-8'), 0) # crc_result = crc16.crc16xmodem(key_name.encode('utf-8'))
            slot = crc_result % 16384
            if slot not in self.slots:
                self.slots[slot]=[key_name]
            else:
                self.slots[slot].append(key_name)

    def _genKeys(self, distribution:int): #each client generates the keys bucket before the experiment starts
        keys=[]
        if distribution==0: #zipf
            i=0
            while i < self.nops_client:
                slot = (np.random.zipf(1.8) % 16384)
                keys.append(self.slots[slot][random.randint(0, (len(self.slots[slot])-1))])
                i+=1
        elif distribution==1: #zipfinv
            i=0
            while i < self.nops_client:
                slot = 16383 - (np.random.zipf(1.8) % 16384)
                keys.append(self.slots[slot][random.randint(0, (len(self.slots[slot])-1))])
                i+=1
        else: #uniform
            i=0
            while i < self.nops_client:
                slot = random.randint(0, 16383)
                keys.append(self.slots[slot][random.randint(0, (len(self.slots[slot])-1))])
                i+=1   
        return keys   

    def _getClusterNodes(self):
        clusterNodes=[]
        rc = KeyDB(host=self.instance.split(":")[0], port=int(self.instance.split(":")[1]), password=None, decode_responses=True)
        for node in rc.execute_command('CLUSTER', 'NODES').split('\n'):
            if len(node)>0 and 'master' in node:
                instance = node.split(' ')[1].split('@')[0]
                clusterNodes.append(ClusterNode(host=instance.split(':')[0], port=int(instance.split(':')[1])))
        rc.close()
        return clusterNodes
    
    def _getKeyDBConnection(self, clusterNodes):
        rc = None
        if self.cluster == True:
            rc = RedisCluster(startup_nodes=clusterNodes, decode_responses=True)
        else:
            rc = KeyDB(host=self.instance.split(':')[0], port=self.instance.split(':')[1], decode_responses=True)
        return rc
    
    def send_request(self, conn, key):
        if random.random() < 0.1:
            # start = time.time()
            # start_logs = datetime.utcnow().strftime('%T.%f')[:-3]
            conn.set(key, self.value)
            # total_time = time.time() - start
            # logging.info(str(start_logs)+","+str(datetime.utcnow().strftime('%T.%f')[:-3])+",set,"+str(total_time*1000)+","+str(key))
        else:
            # start = time.time()
            # start_logs = datetime.utcnow().strftime('%T.%f')[:-3]
            result=conn.get(key)
            # total_time = time.time() - start
            # logging.info(str(start_logs)+","+str(datetime.utcnow().strftime('%T.%f')[:-3])+",get,"+str(total_time*1000)+","+str(key))

    def loadGenerator(self, clusterNodes, id, shared_finish_process, process_start_times, process_end_times, distribution:int):
        keys=self._genKeys(distribution) #generate keys
        logging.debug("Number of keys for client "+str(id)+" "+str(len(keys)))
        conn = self._getKeyDBConnection(clusterNodes)

        process_start_times.put(time.time())
        i = 0
        try:
            for op in keys:
                self.send_request(conn, op)
                i += 1
                process_end_times.put(time.time())    
        finally:
            shared_finish_process.value += 1
            conn.close()
        logging.debug('client id '+str(id)+' finished. Client type: '+str(distribution))

def list_of_ints(arg):
    return list(map(int, arg.split(',')))

if __name__ == "__main__":

    parser = argparse.ArgumentParser(description='KeyDB load generator')

    parser.add_argument('-i', '--instance', type=str, required=True, dest='instance',
                        help='KeyDB instance to monitor. ip:port')
    parser.add_argument('-c', '--cluster_mode', type=bool, required=False, dest='cluster', default=True,
                        help='True if cluster mode, False otherwise')
    parser.add_argument('-d', '--data_size', type=int, required=True, dest='size', default=32,
                        help='Data size in bytes')
    parser.add_argument('-n', '--n_ops_client', type=int, required=False, dest='n_ops', default=10000,
                        help='Number of operations executed per client')
    parser.add_argument('-t', '--clients', type=list_of_ints, required=True, dest='clients',
                        help="Array of clients for the different distributions [zipf, inv_zipf, uniform]")
    args = parser.parse_args()

    cfg = configparser.ConfigParser()
    cfg.read('../conf/cfg.ini')

    LoadGenerator(cfg=cfg, instance=args.instance, cluster=args.cluster, size=args.size, distribution=args.clients, n_ops=args.n_ops)
