#!/usr/bin/env python3
"""
Mission Executor 
"""

import json
import math
import sys
import time

import rospy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
import tf.transformations


# ── tuneable constants ─────────────────────────────────────────────────────────
CONTROL_RATE_HZ      = 20      # control-loop frequency
POSITION_TOL         = 0.12    # metres — "close enough" to waypoint
HEADING_TOL          = 0.05    # radians — "aligned enough"
KP_ANGULAR           = 1.8     # proportional gain for heading error
KP_LINEAR            = 0.6     # proportional gain for distance error
ODOM_TIMEOUT_S       = 5.0     # seconds to wait for first odometry message


def _norm_angle(a: float) -> float:
    """Wrap angle to (-π, π]."""
    return math.atan2(math.sin(a), math.cos(a))


class WaypointFollower:
    """Odometry-based P-controller waypoint follower (ROS Noetic)."""

    def __init__(self, max_linear: float, max_angular: float):
        self.max_linear  = max_linear
        self.max_angular = max_angular

        self._x   = 0.0
        self._y   = 0.0
        self._yaw = 0.0
        self._got_odom = False

        self._cmd_pub = rospy.Publisher("/cmd_vel", Twist, queue_size=1)
        self._odom_sub = rospy.Subscriber("/odom", Odometry, self._odom_cb)

    # ── odometry callback ──────────────────────────────────────────────────────
    def _odom_cb(self, msg: Odometry) -> None:
        p = msg.pose.pose.position
        q = msg.pose.pose.orientation
        self._x, self._y = p.x, p.y
        _, _, self._yaw = tf.transformations.euler_from_quaternion(
            [q.x, q.y, q.z, q.w]
        )
        self._got_odom = True

    def _wait_for_odom(self) -> bool:
        deadline = time.time() + ODOM_TIMEOUT_S
        while not self._got_odom and time.time() < deadline:
            rospy.sleep(0.1)
        if not self._got_odom:
            rospy.logerr("[Executor] No /odom received — is the simulation running?")
        return self._got_odom

    def _stop(self) -> None:
        self._cmd_pub.publish(Twist())

    def _clamp(self, value: float, limit: float) -> float:
        return max(-limit, min(limit, value))

    # ── high-level navigate_to ─────────────────────────────────────────────────
    def navigate_to(self, target_x: float, target_y: float,
                    target_theta: float) -> bool:
        """Drive to (target_x, target_y) then orient to target_theta."""
        rate = rospy.Rate(CONTROL_RATE_HZ)

        # Phase 1 — rotate to face the waypoint
        rospy.loginfo(
            f"[Executor]   → phase 1: rotating toward ({target_x:.2f}, {target_y:.2f})"
        )
        while not rospy.is_shutdown():
            dx   = target_x - self._x
            dy   = target_y - self._y
            dist = math.hypot(dx, dy)

            if dist < POSITION_TOL:
                break   # already there — skip rotation phase

            angle_to_goal  = math.atan2(dy, dx)
            heading_error  = _norm_angle(angle_to_goal - self._yaw)

            if abs(heading_error) < HEADING_TOL:
                break   # aligned — start driving

            twist = Twist()
            twist.angular.z = self._clamp(
                KP_ANGULAR * heading_error, self.max_angular
            )
            self._cmd_pub.publish(twist)
            rate.sleep()

        # Phase 2 — drive forward with heading correction
        rospy.loginfo("[Executor]   → phase 2: driving forward")
        while not rospy.is_shutdown():
            dx   = target_x - self._x
            dy   = target_y - self._y
            dist = math.hypot(dx, dy)

            if dist < POSITION_TOL:
                break

            angle_to_goal = math.atan2(dy, dx)
            heading_error = _norm_angle(angle_to_goal - self._yaw)

            twist = Twist()
            twist.linear.x  = self._clamp(KP_LINEAR * dist, self.max_linear)
            twist.angular.z = self._clamp(
                KP_ANGULAR * heading_error, self.max_angular * 0.5
            )
            self._cmd_pub.publish(twist)
            rate.sleep()

        self._stop()
        rospy.loginfo(
            f"[Executor]   → arrived at ({self._x:.2f}, {self._y:.2f})"
        )

        # Phase 3 — orient to requested final heading
        rospy.loginfo(
            f"[Executor]   → phase 3: orienting to θ={target_theta:.3f} rad"
        )
        while not rospy.is_shutdown():
            heading_error = _norm_angle(target_theta - self._yaw)
            if abs(heading_error) < HEADING_TOL:
                break

            twist = Twist()
            twist.angular.z = self._clamp(
                KP_ANGULAR * heading_error, self.max_angular
            )
            self._cmd_pub.publish(twist)
            rate.sleep()

        self._stop()
        return True


# ── mission runner ─────────────────────────────────────────────────────────────
def execute_mission(mission: dict) -> bool:
    """
    Execute a validated mission plan.

    This function is the only thing that touches /cmd_vel.
    The LLM is never called from here — only the JSON is consumed.
    """
    rospy.init_node("mission_executor", anonymous=False, log_level=rospy.INFO)

    mission_id      = mission.get("mission_id", "unknown")
    waypoints       = mission["waypoints"]
    loops           = mission.get("loops", 1)
    return_to_start = mission.get("return_to_start", False)
    max_lin         = mission.get("max_linear_speed",  0.18)
    max_ang         = mission.get("max_angular_speed", 1.0)

    rospy.loginfo("=" * 60)
    rospy.loginfo(f"[Executor] Mission ID  : {mission_id}")
    rospy.loginfo(f"[Executor] Description : {mission.get('description', '')}")
    rospy.loginfo(f"[Executor] Waypoints   : {len(waypoints)}")
    rospy.loginfo(f"[Executor] Loops       : {loops}")
    rospy.loginfo(f"[Executor] Return home : {return_to_start}")
    rospy.loginfo(f"[Executor] Max speed   : {max_lin} m/s  /  {max_ang} rad/s")
    rospy.loginfo("=" * 60)

    follower = WaypointFollower(max_linear=max_lin, max_angular=max_ang)

    rospy.loginfo("[Executor] Waiting for /odom …")
    if not follower._wait_for_odom():
        return False

    # Build the full sequence for one loop pass
    # return_to_start goes back to the true origin (0,0), not the first waypoint
    sequence = list(waypoints)
    if return_to_start:
        sequence.append({"x": 0.0, "y": 0.0, "theta": 0.0, "label": "home"})

    total_loops = loops
    for loop_num in range(1, total_loops + 1):
        if rospy.is_shutdown():
            rospy.logwarn("[Executor] ROS shutdown — stopping mission")
            return False

        rospy.loginfo(f"[Executor] ── Loop {loop_num}/{total_loops} ──")

        for idx, wp in enumerate(sequence):
            if rospy.is_shutdown():
                return False

            x     = wp["x"]
            y     = wp["y"]
            theta = wp.get("theta", 0.0)
            label = wp.get("label", f"wp{idx}")

            rospy.loginfo(
                f"[Executor] Waypoint {idx + 1}/{len(sequence)}: "
                f"'{label}'  →  ({x:.2f}, {y:.2f}, θ={theta:.2f})"
            )

            ok = follower.navigate_to(x, y, theta)
            if not ok:
                rospy.logerr(f"[Executor] Failed at waypoint '{label}' — aborting")
                return False

            rospy.loginfo(f"[Executor] ✓ Reached '{label}'")

    rospy.loginfo(f"[Executor] Mission '{mission_id}' completed successfully!")
    return True


# ── entry point ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: mission_executor.py <validated_mission.json>")
        sys.exit(1)

    with open(sys.argv[1]) as f:
        data = json.load(f)

    try:
        success = execute_mission(data)
        sys.exit(0 if success else 1)
    except rospy.ROSInterruptException:
        pass
