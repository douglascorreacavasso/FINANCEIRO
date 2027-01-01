import argparse
from pathlib import Path
from .ui import launch
def main():
    p=argparse.ArgumentParser(description='FINANCEIRO local')
    p.add_argument('--db');p.add_argument('--demo',action='store_true')
    args=p.parse_args()
    path=args.db or str(Path.home()/'.financeiro'/('demo.sqlite3' if args.demo else 'ledger.sqlite3'))
    launch(path,args.demo)
if __name__=='__main__':main()
