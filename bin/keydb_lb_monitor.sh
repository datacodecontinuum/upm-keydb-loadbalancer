#!/bin/bash

# Define the path to the .ini file
ini_file="../conf/cfg.ini"

# Check if the configuration file does not exist
if [ ! -f "../conf/cfg.ini" ]; then
    echo "The configuration file does not exist"
    exit 1
fi

home=false
monitor=false
# Read the file line by line
while IFS= read -r line; do
    # Check if the line contains a section
    if [[ "$line" == "["*"]" ]]; then
      if [[ "$line" == *"HOME"* ]]; then
        home=true
        monitor=false
      elif [[ "$line" == *"MONITOR"* ]]; then
        home=false
        monitor=true
      else
        home=false
        monitor=false
      fi
    elif [[ $line == *=* ]]; then
      # Extract key and value pairs
      key="${line%%=*}"
      value="${line#*=}"

      if $home; then
        HOME=$value
      elif $monitor; then
        if [[ "$key" == *"keydb_instance"* ]]; then
          KEYDB_INSTANCE_IP="${value%%:*}"
          KEYDB_INSTANCE_PORT="${value#*:}"
        elif [[ "$key" == *"monitor_port"* ]]; then
          value="${value:1}"
          MONITOR_ENDPOINT="http://"$HOSTNAME":"$value
        fi
      fi
    fi
done < "$ini_file"

IP=''

if [ -z "$HOME" ] || [ -z "$KEYDB_INSTANCE_IP" ] || [ -z "$KEYDB_INSTANCE_PORT" ] || [ -z "$MONITOR_ENDPOINT" ]; then
    echo "Error processing the configuration file"
    exit 1
fi

# Declare an empty array
ips=()

# Get master instances
while IFS= read -r line; do
  if [[ "$line" == *"master"* ]]; then
    stringarray=($line)
    IFS='@' read -r instance string <<< "${stringarray[1]}"
    ips+=($instance)
  fi
done < <(./keydb-cli -c -h $KEYDB_INSTANCE_IP -p $KEYDB_INSTANCE_PORT cluster nodes)

if [ -z "$ips" ]; then
  echo "Error getting KeyDB instances"  
  exit 1
fi

if [ "$1" == "start" ]; then
  for instance in "${ips[@]}"; do

    ./monitor_svc.sh
    
    IFS=':' read -r ip string <<< "$instance"
    
    echo "Launch keydb monitor instance at $instance - monitor svc endpoint $MONITOR_ENDPOINT"
    
    response=$(ssh $ip "cd $HOME/bin; ./instance_monitor.sh $instance $MONITOR_ENDPOINT" 2>&1)
    if [[ "$response" == "" ]]; then
        echo "Screen start successful"
    else
        echo $response
    fi
  done
  exit 0
fi

if [ "$1" == "stop" ]; then
  for instance in "${ips[@]}"; do
    IFS=':' read -r ip string <<< "$instance"
    session_name="keydb-monitor-"$instance
    echo $session_name
    response=$(ssh $ip "screen -r $session_name -X quit" 2>&1)
    if [[ "$response" == "" ]]; then
        echo "Screen session successfully stopped"
    else
        echo $response
    fi
  done
  screen -r keydb-monitor-svc -X quit
  exit 0
fi

#TODO parar o arrancar una sola instancia

echo "Usage: $0 [start|stop]"
echo "start       -- Launch KeyDB Monitor instances."
echo "stop        -- Stop KeyDB Monitor instances."