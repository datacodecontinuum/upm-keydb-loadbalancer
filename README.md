# keydb-loadBalancer

![alt text](image.png)

## Description
Let people know what your project can do specifically. Provide context and add a link to any reference visitors might be unfamiliar with. A list of Features or a Background subsection can also be added here. If there are alternatives to your project, this is a good place to list differentiating factors.

## Badges
On some READMEs, you may see small images that convey metadata, such as whether or not all the tests are passing for the project. You can use Shields to add some to your README. Many services also have instructions for adding a badge.

## Visuals
Depending on what you are making, it can be a good idea to include screenshots or even a video (you'll frequently see GIFs rather than actual videos). Tools like ttygif can help, but check out Asciinema for a more sophisticated method.

## Installation

Install prometheus, node exporter and redis exporter

Extra install grafana

## Usage

Primero actualizar y compilar KeyDB para añadir subscripciones a eventos de tipo GET.
- En el fichero src/t_string.cpp línea 296 añadir: notifyKeyspaceEvent(NOTIFY_STRING,"get",c->argv[1],c->db->id);
- Desde la carpeta KeyDB ejecutar: make
- Parar KeyDB
- Copiar el fichero src/keydb-server en todas la máquinas donde estén las instancias de keydb: scp src/keydb-server lsdX:/ssd/leandata/projects/physics/KeyDB/src/
- Lanzar KeyDB

Para lanzar keydb en modo cluster distribuido se ha creado un script

En cuanto a monitorizar el cluster:

Node exporter en todas las máquinas.

- Nodo máster: Prometheus, Alertmanager, grafana, keydb_monitor_svc, httpAlertReciever
- Nodo instancias keydb: keydb_monitor_instance_svc

Para hacer una prueba
1. lanzar el cluster keydb
```bash
KeyDB/utils/create-cluster$ ./create-distributed-cluster stop; ./create-distributed-cluster clean; ./create-distributed-cluster start; echo "yes" | ./create-distributed-cluster create
```
2. Cargar la db (70 sec)
```bash
$ memtier_benchmark -s 192.168.5.153 -p 30001 --cluster-mode --hide-histogram -n 50000 -d 8192 --ratio="1:0" --key-pattern="P:P"
```
3. Lanzar el monitor de slots
```bash
keydb-loadbalancer/bin$ ./keydb_lb_monitor.sh start
```
4. Lanzar el receptor de alertas
keydb-loadbalancer/src$ screen -dmS httpAlertReceiver python3 httpAlertReceiver.py

5. Lanzar los clientes (máquinas 150 y 151)
```bash
keydb-loadbalancer/src$ python3 load_generator.py -i 192.168.5.153:30001 -d 8192 -n 500000 -t 50,10,10
```

## Contributing
State if you are open to contributions and what your requirements are for accepting them.

For people who want to make changes to your project, it's helpful to have some documentation on how to get started. Perhaps there is a script that they should run or some environment variables that they need to set. Make these steps explicit. These instructions could also be useful to your future self.

You can also document commands to lint the code or run tests. These steps help to ensure high code quality and reduce the likelihood that the changes inadvertently break something. Having instructions for running tests is especially helpful if it requires external setup, such as starting a Selenium server for testing in a browser.

## Authors and acknowledgment
Show your appreciation to those who have contributed to the project.

## License
For open source projects, say how it is licensed.

## Project status
If you have run out of energy or time for your project, put a note at the top of the README saying that development has slowed down or stopped completely. Someone may choose to fork your project or volunteer to step in as a maintainer or owner, allowing your project to keep going. You can also make an explicit request for maintainers.
