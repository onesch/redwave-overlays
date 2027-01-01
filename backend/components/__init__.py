"""
Components: the calculations over the iRacing data that the overlays share.

A component is a class named after one topic (CarComponent, LapTimeComponent,
TimeGapComponent, ...). It does not read iRacing and knows nothing about the
overlays: a service reads the state, passes the values to a component as
iRacing sends them, keeps the result in its own context and builds its
snapshot from it.

- Most components have no state: their methods are static or class methods,
  called on the class.
- A component that remembers across snapshots (TrackTimeLineComponent,
  PitStopComponent, SessionComponent, LapTimeComponent) is created by the
  service that needs it and kept there, one instance per service.
- SessionComponent.session is the only method that takes the whole
  IRSDKState: it builds the SessionContext that several services share.
- The data a component takes or returns is a frozen dataclass whose name ends
  with Context (CarContext, NeighborContext, CarIRatingContext).
"""
