#!/bin/bash

INSTANCE=$1
MONITOR_SVC_ENDPOINT=$2

# Define the path to the .ini file
ini_file="../conf/cfg.ini"

# Check if the configuration file does not exist
if [ ! -f "$ini_file" ]; then
    echo "The configuration file does not exist"
    exit 1
fi

home=false
# Read the file line by line
while IFS= read -r line; do
    # Check if the line contains a section
    if [[ "$line" == "["*"]" ]]; then
      if [[ "$line" == *"HOME"* ]]; then
        home=true
      else
        home=false
      fi
    elif [[ $line == *=* ]]; then
      # Extract key and value pairs
      value="${line#*=}"
      if $home; then
        HOME=$value
      fi
    fi
done < "$ini_file"

if [ -z "$HOME" ]; then
    echo "Error processing the configuration file"
    exit 1
fi

# Check if screen is not installed
if ! command -v screen &> /dev/null; then
    echo "screen is not installed"
    exit 1
fi

# Check if the folder does not exist
if [ ! -d "$HOME/src" ]; then
    echo "Folder does not exist"
    exit 1
fi

# Check if the python file does not exist
if [ ! -f "$HOME/src/keydb_monitor_instance_svc.py" ]; then
    echo "File does not exist"
    exit 1
fi

# Define the Python library you want to check
libraries=("keydb")
installed=false

for library in "${libraries[@]}"; do
    # Check if the library is installed
    if python -c "import importlib.util; importlib.util.find_spec('$library')" &> /dev/null; then
        echo "$library is installed"
        installed=true
    else
        echo "$library is not installed"
        installed=false
    fi
done

if ! $installed; then
    pip3 install -r requirements.txt
fi

session_name="keydb-monitor-"$INSTANCE

cd $HOME/src
screen -dmS $session_name python3 keydb_monitor_instance_svc.py -i $INSTANCE -s $MONITOR_SVC_ENDPOINT

# Check if a screen session with the given name is not running
if ! pgrep -x "screen" > /dev/null || ! screen -ls | grep -q "$session_name"; then
    echo "Screen session '$session_name' is not running"
fi
