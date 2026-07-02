cmake_minimum_required(VERSION 3.0.2)
project(turtlebot3_llm_mission)

find_package(catkin REQUIRED)

catkin_package()

install(DIRECTORY launch schema config
  DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}
)

install(PROGRAMS
  scripts/prompt_interface.py
  scripts/llm_planner.py
  scripts/mission_validator.py
  scripts/mission_executor.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}
)
