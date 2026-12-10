"""Fly the straight gate course. Use --rgb to stream the onboard camera."""
import argparse
import sys

from flight_session import FlightSession


def fly(stream=None, trace=None):
    with FlightSession() as flight:
        while True:
            if stream is not None:
                stream.write(flight.env.render().tobytes())
            if flight.outcome:
                break
            flight.step()
        if trace:
            flight.trace.save(trace)
        return flight.trace.summary()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rgb", action="store_true", help="write 320x180 RGB24 frames at 30 simulated fps to stdout")
    parser.add_argument("--trace", help="save the episode telemetry as CSV")
    args = parser.parse_args()
    if args.rgb and sys.stdout.isatty():
        parser.error("pipe --rgb output to a video consumer")
    result = fly(sys.stdout.buffer if args.rgb else None, args.trace)
    print(f"{result['outcome']} at {result['seconds']:.2f} s; path {result['path_m']:.2f} m", file=sys.stderr)
    sys.exit(0 if result["outcome"] == "goal" else 1)
