import argparse
import numpy as np
import time
import random
import threading
import logging
import sys

import pandas as pd
import binascii

import matplotlib.pyplot as plt

class Plots:    
    def _keysDistribution(self) :
        slots=self._getSlots()
        numKeys=[]
        for slot in slots:
            numKeys.append(len(slots[slot]))
        df = pd.DataFrame.from_dict({'#keys':numKeys})
        print(df)
        df.boxplot(column=['#keys'])
        plt.savefig('KeysDistribution.png')
       

    def _getSlots(self):
        slots={}
        for i in range(0 , 10000000):
            key_name = 'memtier-'+str(i)
            crc_result = binascii.crc_hqx(key_name.encode('utf-8'), 0) # crc_result = crc16.crc16xmodem(key_name.encode('utf-8'))
            slot = crc_result % 16384
            if slot not in slots:
                slots[slot]=[key_name]
            else:
                slots[slot].append(key_name)
        return slots

if __name__ == "__main__":

    parser = argparse.ArgumentParser(description='Plots generator')

    parser.add_argument('-t', '--plot_type', type=str, required=True, dest='plot_type',
                        help='Specify the typo of plot from the available ones [KeysDistribution, SlotsOpsDist]')
    parser.add_argument('-m', '--monitor_svc_endpoint', type=str, required=False, dest='monitor_endpoint', default=True,
                        help='Only required for SlotsOpsDist. ip:port')

    args = parser.parse_args()

    plots = Plots()

    if args.plot_type == 'KeysDistribution':
        plots._keysDistribution()
    elif args.plot_type == 'SlotsOpsDist':
        print('plot')

