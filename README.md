# TurtleBot3 LLM Mission Controller

---

## Prerequisites

- Ubuntu 20.04 LTS
- OpenAI API key (get one at platform.openai.com/api-keys)

---

## Installation

### Step 1 — Copy the project to your machine

```bash
cd ~
unzip turtlebot3_llm_mission.zip
```

### Step 2 — Run the install script

```bash
cd ~/turtlebot3_llm_mission
bash setup.sh
```

This installs ROS Noetic, TurtleBot3, and all Python dependencies automatically.
Takes about 5–10 minutes on first run.

### Step 3 — Reload your terminal

```bash
source ~/.bashrc
```

### Step 4 — Set your OpenAI API key

```bash
echo 'export OPENAI_API_KEY=sk-your-key-here' >> ~/.bashrc
source ~/.bashrc
```

### Step 5 — Verify the installation

```bash
python3 ~/catkin_ws/src/turtlebot3_llm_mission/scripts/mission_validator.py \
        ~/catkin_ws/src/turtlebot3_llm_mission/config/example_missions.json
```

You should see: `VALID`

---

## Running the Demo

Open two terminals.

**Terminal 1 — Launch the simulation:**

```bash
roslaunch turtlebot3_llm_mission simulation.launch
```

Wait for Gazebo and RViz to fully open (about 10–15 seconds).

**Terminal 2 — Run the pipeline:**

```bash
cd ~/catkin_ws/src/turtlebot3_llm_mission/scripts
python3 prompt_interface.py "Patrol the perimeter loop twice and return to start"
```

The robot will start moving in Gazebo automatically.

---

## Example Prompts

```bash
python3 prompt_interface.py "Patrol the perimeter loop twice and return to start"
python3 prompt_interface.py "Drive the inspection route and return to start"
python3 prompt_interface.py "Drive a 2 metre square loop once"
python3 prompt_interface.py "Do 3 laps of a triangular route"
```

---

## Docker (Alternative — no manual install needed)

```bash
cd turtlebot3_llm_mission
docker build -t tb3-llm .

xhost +local:docker
docker run -it --rm \
  -e DISPLAY=$DISPLAY \
  -v /tmp/.X11-unix:/tmp/.X11-unix \
  -e OPENAI_API_KEY=sk-your-key-here \
  tb3-llm
```

Then run Terminal 1 and Terminal 2 commands inside the container.
