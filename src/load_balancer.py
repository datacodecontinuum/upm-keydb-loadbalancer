import configparser
import logging
import time
from threading import Thread
import requests

from prometheus_api_client import PrometheusConnect
import pandas as pd

from keydb import KeyDB
import redis

class Loadbalancer:
    def __init__(self, cfg):
        self.cfg = cfg
        logging.basicConfig(format=self.cfg['LOGGING']['format'], level=getattr(logging,self.cfg['LOGGING']['level']), datefmt="%H:%M:%S")
        self.instance=self.cfg['LOAD_BALANCER']['keydb_instance']
        self.prometheus_connection = PrometheusConnect(self.cfg['PROMETHEUS']['protocol']+self.cfg['PROMETHEUS']['ip']+':'+self.cfg['PROMETHEUS']['port'])
        self.keydb_slots=16384
        self.maxCPUAllowed=int(self.cfg['LOAD_BALANCER']['cpu_overloaded_percent'])
        self.monitor_svc=self.cfg['LOAD_BALANCER']['monitor_svc_endpoint']

        self.instace_resource_usage=None
        self.max=None
        self.min=None
        self.slotsPerInstance=None
        self.nodesId=None
        
        t = Thread(target=self._getMetrics)
        t.start()

    def _getMetrics(self):
        while True:
            data={}
            self.nodesId={}

            db = KeyDB(host=self.instance.split(':')[0], port=int(self.instance.split(':')[1]), decode_responses=True)
            nodes = db.cluster('NODES')
            db.close()
            for node in nodes:
                self.nodesId[node]=nodes[node]['node_id']

            for metric in self.prometheus_connection.custom_query(f"(100/redis_server_threads_total)*(rate(redis_cpu_sys_seconds_total[1m])+rate(redis_cpu_user_seconds_total[1m]))"): #keydb instance cpu usage
                data[(metric['metric']['instance']).replace('redis://','')]=[round(float(metric['value'][1]),2)]

            for metric in self.prometheus_connection.custom_query(f"(redis_memory_used_bytes*100)/redis_memory_max_bytes"): #keydb instance memory usage
                data[(metric['metric']['instance']).replace('redis://','')].append(round(float(metric['value'][1]),2))
            
            for metric in self.prometheus_connection.custom_query(f"redis_memory_max_bytes"): #keydb instance max memory allocated
                data[(metric['metric']['instance']).replace('redis://','')].append(round(float(metric['value'][1]),2))
        
            for instance in data: #most loaded slot
                x = requests.get(self.monitor_svc+'/metrics?instance='+instance+'&max=total')
                if x.status_code==200:
                    print(instance+" slot: "+str(x.json()['slot'])+" nops: "+str(x.json()['nOps']))
                    data[instance].append(int(x.json()['slot']))
                else:
                    data[instance].append(-1)

            for metric in self.prometheus_connection.custom_query(f"redis_db_keys"):
                data[(metric['metric']['instance']).replace('redis://','')].append(round(float(metric['value'][1]),2))

            for metric in self.prometheus_connection.custom_query(f"redis_memory_used_bytes"): #keydb instance memory usage
                data[(metric['metric']['instance']).replace('redis://','')].append(round(float(metric['value'][1]),2))
                data[(metric['metric']['instance']).replace('redis://','')].append(round(float(metric['value'][1])/(self.keydb_slots/len(data)),2)) #aproximación
                data[(metric['metric']['instance']).replace('redis://','')].append(round(float(data[(metric['metric']['instance']).replace('redis://','')][0]/(self.keydb_slots/len(data))),2)) #aproximación


            self.instance_resource_usage=pd.DataFrame(data=data, index=['cpu', 'mem%', 'max_mem', 'slot', 'items', 'mem', 'avg_slot_size', 'avg_slot_cpu'])
            logging.debug(self.instance_resource_usage)
            self.instance_resource_usage=self.instance_resource_usage.astype('float32', True)
            self.max=self.instance_resource_usage.idxmax('columns')
            self.min=self.instance_resource_usage.idxmin('columns')
            logging.debug(self.max)
            logging.debug(self.min)
            logging.debug(self.nodesId)

            self.slotsPerInstance=self.keydb_slots/len(self.instance_resource_usage.columns) #aproximación
            logging.info('Metrics collected')
            time.sleep(int(self.cfg['LOAD_BALANCER']['interval_metrics_sec']))

    def balancer(self):
        #Check if the destination instance has enough resources to host the slot
        if self.max['cpu']!=self.min['cpu']:
            if self.instance_resource_usage[self.min['cpu']]['cpu']+self.instance_resource_usage[self.max['cpu']]['avg_slot_cpu'] < (self.maxCPUAllowed-5) and self.instance_resource_usage[self.min['cpu']]['mem']+self.instance_resource_usage[self.max['cpu']]['avg_slot_size']<self.instance_resource_usage[self.min['cpu']]['max_mem']:
                return self.moveSlot(self.max['cpu'], self.min['cpu'], str(self.instance_resource_usage[self.max['cpu']]['slot']).split('.')[0], int(self.instance_resource_usage[self.max['cpu']]['items']/self.slotsPerInstance), self.nodesId)
            else:
                #Send a message to deploy a new instance and the move the slot 
                logging.warning('Not enough resources available. Please deploy a new instance and then move the slot')
                return 'Not enough resources available. Please deploy a new instance and then move the slot'
            
        elif self.max['mem%']!=self.min['mem%']:
            if self.instance_resource_usage[self.min['cpu']]['cpu']+self.instance_resource_usage[self.max['cpu']]['avg_slot_cpu'] < (self.maxCPUAllowed-5) and self.instance_resource_usage[self.min['cpu']]['mem']+self.instance_resource_usage[self.max['cpu']]['avg_slot_size']<self.instance_resource_usage[self.min['cpu']]['max_mem']:
                return self.moveSlot(self.max['mem%'], self.min['mem%'], str(self.instance_resource_usage[self.max['mem%']]['slot']).split('.')[0], int(self.instance_resource_usage[self.max['cpu']]['items']/self.slotsPerInstance), self.nodesId)
            else:
                #Send a message to deploy a new instance and the move the slot 
                logging.warning('Not enough resources available. Please deploy a new instance and then move the slot')
                return 'Not enough resources available. Please deploy a new instance and then move the slot'
        else:
            logging.warning('Nothing to do')
            return 'Nothing to do'

    def moveSlot(self, source: str, destination: str, slot: str, itemsSlotAprox: int, nodesId: dict):
        #Move the slot
        logging.info('Move slot: ' +slot+' from '+source+' to '+destination)
        start_time=time.time()
        total_keys_move=0
        with KeyDB(host=source.split(':')[0], port=int(source.split(':')[1]), decode_responses=True) as source_node:
            with KeyDB(host=destination.split(':')[0], port=int(destination.split(':')[1]), decode_responses=True) as destination_node:
                try:
                    destination_node.cluster('setslot', slot, 'IMPORTING', nodesId[source])
                    source_node.cluster('setslot', slot, 'MIGRATING', nodesId[destination])
                    keys_slot = source_node.cluster('getkeysinslot', slot, itemsSlotAprox)
                    total_keys_move = len(keys_slot)
                    while keys_slot:
                        source_node.migrate(destination.split(':')[0], int(destination.split(':')[1]), keys_slot, self.cfg['LOAD_BALANCER']['destination_db'], self.cfg['LOAD_BALANCER']['timeout'])
                        keys_slot = source_node.cluster('getkeysinslot', slot, itemsSlotAprox+int(self.cfg['LOAD_BALANCER']['number_keys_migrate']))
                        total_keys_move += len(keys_slot)
                    destination_node.cluster('setslot', slot, 'NODE', nodesId[destination])
                    destination_node.close()
                    source_node.cluster('setslot', slot, 'NODE', nodesId[destination])
                    source_node.close()
                except redis.exceptions.ResponseError as e:
                    logging.error(f"Error: {e}")
                    return f"Error: {e}"
        logging.info('Move latency: ' + str(round((time.time() - start_time)*1000,2)) + 'ms, '+ str(total_keys_move)+' keys moved')
        return 'Moved slot: ' +slot+' from '+source+' to '+destination+'. Move latency: ' + str(round((time.time() - start_time)*1000,2)) + 'ms, '+ str(total_keys_move)+' keys moved'

if __name__ == "__main__":
    cfg = configparser.ConfigParser()
    cfg.read('../conf/cfg.ini')
    balancer = Loadbalancer(cfg)