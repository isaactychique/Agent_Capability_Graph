"""Registry snapshot and live tool inventory, with separate explicit commands."""
import argparse
import asyncio
from pathlib import Path
from .registry import normalize
from .collect import collect
from .publish import export


def main():
    ap=argparse.ArgumentParser(description=__doc__);commands=ap.add_subparsers(dest='command',required=True)
    p=commands.add_parser('normalize');p.add_argument('--snapshot',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p=commands.add_parser('collect');p.add_argument('--run',type=Path,required=True);p.add_argument('--concurrency',type=int,default=32);p.add_argument('--limit',type=int);p.add_argument('--timeout',type=int,default=30);p.add_argument('--retry-status',action='append',default=[]);p.add_argument('--attempts',type=int,default=2)
    p=commands.add_parser('export');p.add_argument('--run',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=ap.parse_args()
    if args.command=='normalize':normalize(args.snapshot,args.output)
    elif args.command=='export':export(args.run,args.output)
    else:
        if not 1<=args.concurrency<=128 or not 1<=args.timeout<=180 or not 1<=args.attempts<=3 or args.limit is not None and args.limit<1:ap.error('Invalid collection bounds')
        asyncio.run(collect(args.run,args.concurrency,args.limit,args.retry_status,args.timeout,args.attempts))


if __name__=='__main__':main()
