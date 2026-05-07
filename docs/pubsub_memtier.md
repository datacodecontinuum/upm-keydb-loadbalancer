Estado inicial de las instancias para hacer las pruebas: 

```
dcunavi@lsd2:/local/dcunavi/KeyDB/utils/create-cluster$ ./dist-create-cluster.sh start
Starting 138.100.12.164:30001
Starting 138.100.12.205:30001
Starting 138.100.12.240:30001
dcunavi@lsd2:/local/dcunavi/KeyDB/utils/create-cluster$ ./dist-create-cluster.sh create
Performing hash slots allocation on 3 nodes...
Master[0] -> Slots 0 - 5460
Master[1] -> Slots 5461 - 10922
Master[2] -> Slots 10923 - 16383
M: b5c1e04ef1f15763d228381a2ab617b8cb653467 138.100.12.164:30001
   slots:[0-5460] (5461 slots) master
M: 3bb588b9ebda85a5014dc3345586786400ce4931 138.100.12.205:30001
   slots:[5461-10922] (5462 slots) master
M: 0c9556e624aec6ab675e79563244fa55feb6497e 138.100.12.240:30001
   slots:[10923-16383] (5461 slots) master
Can I set the above configuration? (type 'yes' to accept): yes
Nodes configuration updated
Assign a different config epoch to each node
Sending CLUSTER MEET messages to join the cluster
Waiting for the cluster to join
.
Performing Cluster Check (using node 138.100.12.164:30001)
M: b5c1e04ef1f15763d228381a2ab617b8cb653467 138.100.12.164:30001
   slots:[0-5460] (5461 slots) master
M: 0c9556e624aec6ab675e79563244fa55feb6497e 138.100.12.240:30001
   slots:[10923-16383] (5461 slots) master
M: 3bb588b9ebda85a5014dc3345586786400ce4931 138.100.12.205:30001
   slots:[5461-10922] (5462 slots) master
[OK] All nodes agree about slots configuration.
Check for open slots...
Check slots coverage...
[OK] All 16384 slots covered.
```

![Ini](images_pubsub_memtier/image4.png)
![Ini](images_pubsub_memtier/image5.png)


10.000 keys/slot
1kb data size 






**SIN MONITOR**
~$ memtier_benchmark -s 138.100.12.164 -p 30001 --requests=500000 --data-size=1024 --key-maximum=9999 --cluster-mode --hide-histogram
Resultado memtier:
![Ini](images_pubsub_memtier/image1.png)
![Ini](images_pubsub_memtier/image6.png)

**CON MONITOR**
~$ memtier_benchmark -s 138.100.12.164 -p 30001 --requests=500000 --data-size=1024 --key-maximum=9999 --cluster-mode --hide-histogram
Resultado memtier:
![Ini](images_pubsub_memtier/image2.png)
![Ini](images_pubsub_memtier/image7.png)

->+ 35.1% cpu instance
->+ 0.30ms avg. latency




Una de las opciones para realizar la monitorización de todas las operaciones que se realizan en la base de datos de Keydb, es la utilización del comando **MONITOR**, el cual permite monitorizar en tiempo real todas las operaciones realizadas en el servidor de base de datos. Sin embargo, la utilización de este comando provoca un gran impacto en el rendimiento del servidor. 

El sistema **Pub/Sub** de Keydb ofrece canales predefinidos para las llamadas set y del, lo que facilita enormemente la implementación del monitorizador. Sin embargo, para obtener un registro completo de todas las operaciones realizadas en la base de datos, fue necesario realizar modificaciones adicionales en el código de Keydb. Específicamente, se adaptó el código para capturar también las llamadas get, permitiendo así obtener un registro exhaustivo de todas las interacciones con la base de datos.

Del mismo modo que cuando se realizan operaciones de tipo set, del, incrby, setrange… En el código de cada uno de estos comandos se realiza la siguiente instrucción:
notifyKeyspaceEvent(NOTIFY_STRING, <operation_type>,c->argv[1],c->db->id);
Sin embargo, para el método get no se encuentra esta línea y por tanto no existe un canal predefinido para este tipo de operacione. Para poder crear este canal hay que añadir esta línea de código en el fichero t_string.cpp en el método getGenericCommand y en concreto en la línea 295:

![Ini](images_pubsub_memtier/image3.png)












