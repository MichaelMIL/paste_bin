"""CLI entry point: python3 -m pastebin [-p PORT] [-b ADDR]"""

import argparse

from . import config
from .handler import serve


def main():
    parser = argparse.ArgumentParser(
        prog="pastebin",
        description="Local paste bin: post text and files, list and download them.")
    parser.add_argument("port_pos", nargs="?", type=int, metavar="PORT",
                        help=argparse.SUPPRESS)  # legacy positional form
    parser.add_argument("-p", "--port", type=int, default=None,
                        help=f"port to listen on (default: {config.DEFAULT_PORT})")
    parser.add_argument("-b", "--bind", default=config.DEFAULT_BIND,
                        help=f"address to bind (default: {config.DEFAULT_BIND} "
                             "— all interfaces)")
    args = parser.parse_args()
    port = args.port if args.port is not None else (args.port_pos
                                                    or config.DEFAULT_PORT)
    serve(bind=args.bind, port=port)


if __name__ == "__main__":
    main()
