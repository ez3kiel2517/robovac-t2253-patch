# RoboVac T2253 Patch

Temporary helper integration that applies the T2253 (G30 Hybrid) fix to the
installed `robovac` integration files:

- resume paused cleaning by writing DP122 `Continue`
- return to dock with boolean `True` on DP101
