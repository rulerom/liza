# CAN RTSP endurance evidence · 30 November 2026

Observations of the existing macOS PID 74349, started 23 November 2026.
This is an operational checkpoint, not a throughput benchmark or an availability test.
The process was neither signalled nor restarted while collecting these records.

- `snapshot.json`: read-only process/socket observation and sanitized recent health records.
- `resource-observations.json`: two earlier `ps` observations from the same conversation,
  transcribed with their actual observation times; not a periodic resource time series.
- `can-generations.json`: ordered extraction of generation/registration/job/VGB1 events.

The initial two stdout lines belong to an earlier registration-only process and are
excluded. The remaining sequence starts at the last `generation=1` record for the
current PID. The source stdout/stderr prefixes are hashed in the snapshot; full logs
and credentials remain private. Generation and health lines contain no wall-clock
timestamps, so this dataset does not assign times or causes to reconnect events.

Generation 14 counts attempts, not successful sessions: 14 attempts, 10 registration
confirmations, seven accepted assignments and seven VGB1 ACK messages are observed.
Resource snapshots cover only about 22 minutes on 30 November. They do not prove
absence of leaks during the preceding week. RTP counters reset and are not a
cumulative delivery total. Binary identity is recorded; a full build/toolchain
manifest was not captured for this run.

See the site report: `docs/can-rtsp-endurance.md`.
