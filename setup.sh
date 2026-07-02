#!/bin/bash
# setup.sh — Install all dependencies for turtlebot3_llm_mission on Ubuntu 20.04
# Run once as a normal user with sudo privileges.
# Usage:  bash setup.sh

set -e
echo "=== TurtleBot3 LLM Mission — Dependency Installer ==="
echo "Tested on: Ubuntu 20.04 LTS + ROS Noetic"
echo ""

# ── 1. ROS Noetic (skip if already installed) ──────────────────────────────────
if ! command -v roscore &>/dev/null; then
  echo "[1/5] Installing ROS Noetic Desktop Full..."
  sudo sh -c 'echo "deb http://packages.ros.org/ros/ubuntu focal main" \
      > /etc/apt/sources.list.d/ros-latest.list'
  curl -s https://raw.githubusercontent.com/ros/rosdistro/master/ros.asc \
      | sudo apt-key add -
  sudo apt-get update
  sudo apt-get install -y ros-noetic-desktop-full python3-rosdep \
      python3-rosinstall python3-rosinstall-generator python3-wstool build-essential
  sudo rosdep init || true
  rosdep update
  echo "source /opt/ros/noetic/setup.bash" >> ~/.bashrc
  source /opt/ros/noetic/setup.bash
else
  echo "[1/5] ROS Noetic already installed — skipping"
  source /opt/ros/noetic/setup.bash
fi

# ── 2. TurtleBot3 packages ─────────────────────────────────────────────────────
echo "[2/5] Installing TurtleBot3 ROS packages..."
sudo apt-get install -y \
    ros-noetic-turtlebot3 \
    ros-noetic-turtlebot3-simulations \
    ros-noetic-turtlebot3-navigation \
    ros-noetic-robot-state-publisher \
    ros-noetic-tf \
    python3-catkin-tools

# ── 3. Python dependencies ─────────────────────────────────────────────────────
echo "[3/5] Installing Python dependencies..."
pip3 install --upgrade requests jsonschema

# ── 4. Build catkin workspace ──────────────────────────────────────────────────
echo "[4/5] Building catkin workspace..."
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS="$HOME/catkin_ws"

mkdir -p "$WS/src"

# Symlink or copy this package into the workspace
if [ ! -e "$WS/src/turtlebot3_llm_mission" ]; then
    ln -s "$SCRIPT_DIR" "$WS/src/turtlebot3_llm_mission"
    echo "  Linked $SCRIPT_DIR → $WS/src/turtlebot3_llm_mission"
fi

cd "$WS"
catkin_make

# ── 5. Environment ─────────────────────────────────────────────────────────────
echo "[5/5] Updating ~/.bashrc..."
BASHRC_LINES=(
    "source /opt/ros/noetic/setup.bash"
    "source $WS/devel/setup.bash"
    "export TURTLEBOT3_MODEL=burger"
)
for line in "${BASHRC_LINES[@]}"; do
    grep -qxF "$line" ~/.bashrc || echo "$line" >> ~/.bashrc
done

chmod +x "$SCRIPT_DIR"/scripts/*.py

echo ""
echo "=== Installation complete! ==="
echo ""
echo "IMPORTANT: Set your OpenAI API key before running:"
echo "  export OPENAI_API_KEY=sk-..."
echo ""
echo "Then follow the README.md Quick Start section."
