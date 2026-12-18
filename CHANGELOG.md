# Changelog

## 0.2.0

### Breaking

- `pyrobotik.external.Pose.message()` is removed. It wrote a pose as the JSON-RPC protocol does, which is a detail of `Session`: give a `Pose` to `Session.reset` and `Session.step`, they write it.

## 0.1.0

- `pyrobotik.external`: `Session` plays a scenario or the runs of an experiment with another simulator (JSON-RPC 2.0 over TCP).
