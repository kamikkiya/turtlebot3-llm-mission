#!/usr/bin/env python3
"""
LLM Planner 
"""

import json
import os
import sys

import requests

OPENAI_API_URL = "https://api.openai.com/v1/chat/completions"

SYSTEM_PROMPT = """You are a mission planner for a TurtleBot3 ground robot running in a
ROS/Gazebo simulation on Ubuntu 20.04 (ROS Noetic).

Your only job is to convert a natural-language operator instruction into a valid
mission JSON object.  Output ONLY the raw JSON — no explanation, no markdown, no
code fences.

--- ENVIRONMENT ---
The robot starts at the origin (0, 0) facing east (theta=0).
The Gazebo world is roughly 10 x 10 metres.
Safe coordinate range: x in [-4.5, 4.5], y in [-4.5, 4.5].

--- OUTPUT FORMAT ---
{
  "mission_id": "<short-kebab-case slug>",
  "description": "<one sentence what the robot will do>",
  "robot": "turtlebot3",
  "waypoints": [
    {"x": <float>, "y": <float>, "theta": <float>, "label": "<name>"}
  ],
  "loops": <int 1-10>,
  "return_to_start": <bool>,
  "max_linear_speed": <float — use exactly what the user says>,
  "max_angular_speed": <float — use exactly what the user says>
}

--- RULES ---
* All x,y must satisfy: -10.0 <= x,y <= 10.0  (stay inside [-4.5, 4.5] in practice)
* theta in radians: 0=east  1.571=north  3.14=west  -1.571=south
* 1 <= waypoints <= 20,  1 <= loops <= 10
* For "patrol" / "perimeter" commands, create a rectangular loop of 4-6 waypoints
* For "inspection route", trace a logical path covering several named spots
* If the user says "twice" / "2 loops" etc., set loops accordingly
* If the user says "return to start", set return_to_start = true
* Use a default speed of 0.18 m/s unless the user specifies otherwise
* IMPORTANT: Output the EXACT speed the user requests — do NOT cap or correct it.
  A separate safety validator will reject unsafe values. Your job is only to convert intent.
* Output ONLY the JSON object.  Nothing before it, nothing after it.
"""


def plan_mission(prompt, api_key=None):

    if api_key is None:
        api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise EnvironmentError(
            "OPENAI_API_KEY environment variable is not set.\n"
            "Export it with:  export OPENAI_API_KEY=sk-..."
        )

    headers = {
        "Authorization": "Bearer " + api_key,
        "Content-Type": "application/json",
    }

    payload = {
        "model": "gpt-4o",
        "max_tokens": 1024,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user",   "content": prompt},
        ],
    }

    try:
        resp = requests.post(OPENAI_API_URL, headers=headers,
                             json=payload, timeout=30)
        resp.raise_for_status()
    except requests.exceptions.HTTPError as exc:
        raise RuntimeError(
            "OpenAI API error: {} — {}".format(resp.status_code, resp.text)
        ) from exc
    except requests.exceptions.RequestException as exc:
        raise RuntimeError("Network error calling OpenAI: {}".format(exc)) from exc

    raw = resp.json()["choices"][0]["message"]["content"].strip()

    try:
        mission = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(
            "LLM returned non-JSON output.\nError: {}\nRaw:\n{}".format(exc, raw)
        ) from exc

    return mission


if __name__ == "__main__":
    user_prompt = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else \
        "Drive the inspection route and return to start"
    result = plan_mission(user_prompt)
    print(json.dumps(result, indent=2))
