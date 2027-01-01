import argparse,tempfile
from pathlib import Path
from .ui import launch
def main():
    p=argparse.ArgumentParser(description='FINANCEIRO candidato educativo isolado')
    p.add_argument('--demo',action='store_true')
    args=p.parse_args()
    if not args.demo:p.error('Candidato exige --demo; nenhuma base real será aberta')
    with tempfile.TemporaryDirectory(prefix='financeiro-fixture-') as d:launch(str(Path(d)/'fixture.sqlite3'),True)
if __name__=='__main__':main()
