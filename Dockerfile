# ── Stage 1: ROS Noetic on Ubuntu 20.04 with full desktop tools ───────────────
FROM osrf/ros:noetic-desktop-full

LABEL maintainer="you@example.com"
LABEL description="TurtleBot3 LLM Mission Controller — ROS Noetic + Gazebo + TurtleBot3"

# ── system packages ────────────────────────────────────────────────────────────
RUN apt-get update && apt-get install -y --no-install-recommends \
      ros-noetic-turtlebot3 \
      ros-noetic-turtlebot3-simulations \
      ros-noetic-turtlebot3-navigation \
      ros-noetic-robot-state-publisher \
      ros-noetic-gazebo-ros-pkgs \
      ros-noetic-tf \
      python3-pip \
      python3-catkin-tools \
      git \
    && rm -rf /var/lib/apt/lists/*

# ── Python dependencies ────────────────────────────────────────────────────────
RUN pip3 install --no-cache-dir requests jsonschema

# ── TurtleBot3 model (Burger is lightest) ─────────────────────────────────────
ENV TURTLEBOT3_MODEL=burger

# ── catkin workspace ───────────────────────────────────────────────────────────
ENV CATKIN_WS=/root/catkin_ws
RUN mkdir -p $CATKIN_WS/src

COPY . $CATKIN_WS/src/turtlebot3_llm_mission/

RUN /bin/bash -c "\
    source /opt/ros/noetic/setup.bash && \
    cd $CATKIN_WS && \
    catkin_make && \
    echo 'source $CATKIN_WS/devel/setup.bash' >> /root/.bashrc"

# ── make scripts executable ────────────────────────────────────────────────────
RUN chmod +x $CATKIN_WS/src/turtlebot3_llm_mission/scripts/*.py

# ── entrypoint: source ROS and run bash ───────────────────────────────────────
COPY docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh

WORKDIR $CATKIN_WS
ENTRYPOINT ["/docker-entrypoint.sh"]
CMD ["bash"]
