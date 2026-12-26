"""FRONTIER offline TEST planning and evidence reproduction."""

from argparse import ArgumentParser
from pathlib import Path

from cryptogenesis.codec import canonical, loads
from cryptogenesis.research_storage import read_bounded

from . import campaign, lifecycle, planner, transfer


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='mode', required=True)
    commands.add_parser('discover', help='rank the bounded portfolio and verify pinned sources')
    for name, help_text in [('plan', 'optimal queue, outage curve and checked schedules'),
                            ('compare', 'compare six maintenance durations on one request')]:
        sub = commands.add_parser(name, help=help_text)
        sub.add_argument('request', nargs='?', type=Path, default=lifecycle.HERE / 'example.json')
        if name == 'plan':
            sub.add_argument('--compact', action='store_true', help='omit minute-by-minute scores')
    for name, help_text in [('study', 'run the two fixed cohorts and retain the local evidence'),
                            ('transfer', 'run the two fresh batch cohorts and both regression cohorts')]:
        sub = commands.add_parser(name, help=help_text)
        sub.add_argument('directory', type=Path, help='fresh output directory')
        sub.add_argument('--timed', action='store_true', help='repeat interleaved timing and measure allocations')
    commands.add_parser('verify', help='verify published receipts and recompute the performance gates')
    args = parser.parse_args()
    try:
        if args.mode == 'discover':
            result = lifecycle.discovery()
        elif args.mode in ('plan', 'compare'):
            request = loads(read_bounded(args.request, 65536))
            result = (planner.plan if args.mode == 'plan' else planner.compare)(request)
            if args.mode == 'plan' and args.compact:
                for day in result['days'].values():
                    day.pop('points_by_start')
        elif args.mode == 'verify':
            from .audit import published
            from .successor import verify
            result = published() | {'successor': verify()}
        else:
            runner = campaign if args.mode == 'study' else transfer
            result = runner.run(args.directory, timed=args.timed)
            from .audit import match
            match(args.directory, args.mode)
            result['published_decisions_match'] = True
        print(canonical(result).decode('ascii'))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
