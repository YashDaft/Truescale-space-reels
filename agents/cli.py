"""The command-line program.

    uv run truescale setup              create the pipeline's tables in your Neon database (once)
    uv run truescale make "a topic"     make a reel; it pauses for your review
    uv run truescale resume REEL_ID     come back to a reel waiting for your review
"""

import argparse
import sys
import uuid
from contextlib import contextmanager

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from agents.config import load_settings
from agents.graph import build_graph
from agents.models import make_models
from agents.render import Renderer, slug
from agents.tools import McpToolBox


@contextmanager
def connect(settings):
    """The checkpointer that saves each reel's progress in Neon.

    A small pool rather than one connection: rendering takes minutes, and an idle
    connection can be closed by the server meanwhile. The pool checks a connection
    before handing it out and replaces it if it's dead.
    """
    if not settings.database_url:
        sys.exit("DATABASE_URL is not set. Add your Neon connection string to the .env file (see README).")
    # The same connection settings PostgresSaver.from_conn_string uses
    options = {"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row}
    with ConnectionPool(settings.database_url, kwargs=options, min_size=1, max_size=2, check=ConnectionPool.check_connection, open=True) as pool:
        yield PostgresSaver(pool)


def show_review(payload: dict) -> None:
    print("\n" + "=" * 60)
    print(f"REVIEW: {payload['title']}   (reel {payload['reel_id']})")
    if payload.get("stop_reason"):
        print(f"\nThe pipeline stopped: {payload['stop_reason']}")
        for problem in payload.get("problems", []):
            print(f"  - {problem}")
    if payload.get("video"):
        print(f"\nVideo: {payload['video']}")
    print("\nOn-screen lines:")
    for line in payload.get("lines", []):
        print(f"  {line}")
    if payload.get("dropped"):
        print("\nDropped because they couldn't be verified:")
        for line in payload["dropped"]:
            print(f"  {line}")
    if payload.get("frame_problems"):
        print("\nThe frame check found:")
        for report in payload["frame_problems"]:
            print(f"  frame {report['frame']}: {report['problem']}")
    print("=" * 60)


def ask() -> dict:
    print("\nType  y  to approve,  n  to reject, or write notes for a new version.")
    answer = input("> ").strip()
    if answer.lower() in ("y", "yes"):
        return {"approved": True, "notes": ""}
    if answer.lower() in ("n", "no", ""):
        return {"approved": False, "notes": ""}
    return {"approved": False, "notes": answer}


def run(graph, reel_id: str, first_input) -> None:
    config = {"configurable": {"thread_id": reel_id}, "recursion_limit": 100}
    payload = first_input
    while True:
        result = graph.invoke(payload, config)
        interrupts = result.get("__interrupt__")
        if not interrupts:
            break
        show_review(interrupts[0].value)
        payload = Command(resume=ask())

    status = result.get("status")
    if status == "done":
        print(f"\nDone. Everything is in {result['output_dir']}")
    elif status == "stopped":
        print(f"\nStopped: {result.get('stop_reason')}")
        for problem in result.get("problems", []):
            print(f"  - {problem}")
    else:
        print(f"\nFinished with status: {status}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="truescale", description="Make verified space reels.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("setup", help="create the pipeline's tables in your database (once)")
    make = commands.add_parser("make", help="make a reel about a topic")
    make.add_argument("topic")
    resume = commands.add_parser("resume", help="continue a reel that is waiting for review")
    resume.add_argument("reel_id")
    args = parser.parse_args()

    settings = load_settings()
    with connect(settings) as saver:
        saver.setup()  # creates the tables if they don't exist yet
        if args.command == "setup":
            print("The database is ready.")
            return
        graph = build_graph(make_models(settings), McpToolBox, Renderer(settings), settings).compile(checkpointer=saver)
        if args.command == "make":
            reel_id = f"{slug(args.topic)}-{uuid.uuid4().hex[:6]}"
            print(f"Making reel {reel_id}. This takes a few minutes.")
            run(graph, reel_id, {"topic": args.topic, "reel_id": reel_id, "status": "working", "model_calls": 0})
        else:
            run(graph, args.reel_id, None)


if __name__ == "__main__":
    main()
