import argparse
import sys

from . import shell


def main(argv=None):
    parser = argparse.ArgumentParser(prog="minios")
    parser.add_argument("--script", metavar="FILE")
    parser.add_argument("--seed", type=int, default=0, metavar="N")
    args = parser.parse_args(argv)
    return shell.main(args.script, args.seed)


if __name__ == "__main__":
    sys.exit(main())
