---
tags: [aquarium-dream-skills]
max_turns: 60
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash, Agent]
---

I'm making a 40-second underwater animation in Blender with four scenes that dissolve into each other (timeline.json, and a script per scene in scenes/). Each scene has a little shoal of fish, and in my test render the fish pop to a different place at every dissolve. I want the same twelve fish to swim through the whole film. Set that up for me: make the motion, show me it's sound, and tell me exactly what each scene script has to do. If any of my scenes is a problem for the fish, tell me which and why. My Blender code will want the motion as a NumPy file, shoal.npz: pos[frame, fish, xyz] in mm and fwd[frame, fish, xyz] for the way each fish points.

Input files: timeline.json, scenes/reef.py, scenes/wreck.py, scenes/kelp.py, scenes/cavern.py
