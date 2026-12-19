"""
Components: the calculations over the iRacing data that the overlays share.

A component is a class named after one topic (CarComponent, LapTimeComponent,
TimeGapComponent, ...). It knows nothing about the IRSDK service or the
overlays: a service reads the telemetry, passes the values to a component as
iRacing sends them, keeps the result in its own context and builds its
snapshot from it.

- Most components have no state: their methods are static or class methods,
  called on the class.
- A component that remembers across snapshots (TrackTimeLineComponent,
  PitStopComponent, SessionComponent, LapTimeComponent) is created by the
  service that needs it and kept there, one instance per service.
- The data a component takes or returns is a frozen dataclass whose name ends
  with Context (CarContext, NeighborContext, CarIRatingContext).
"""
