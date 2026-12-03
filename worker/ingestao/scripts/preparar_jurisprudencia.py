"""Executa EDA de agregados e/ou limpeza em lotes das fontes auditadas."""
import argparse
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--etapa',choices=['eda','estrutura','todas'],default='todas')
    args=parser.parse_args()
    if args.etapa in ('eda','todas'):
        from worker.ingestao.jurisprudencia.eda import run
        folder,result=run(ROOT)
        print('EDA concluída:',folder,flush=True)
    if args.etapa in ('estrutura','todas'):
        from worker.ingestao.jurisprudencia.structure import run
        folder,result=run(ROOT)
        print('Estruturação concluída:',folder,flush=True)
        print('Registros preservados:',result['registros'],flush=True)
