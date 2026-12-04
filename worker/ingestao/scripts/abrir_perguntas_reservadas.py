"""Somente depois do congelamento: exibe as perguntas para anotar referências antes da avaliação."""
from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from worker.ingestao.jurisprudencia.teste_final_chunking import reserved_for_annotation
if __name__=='__main__':
    for q in reserved_for_annotation(ROOT):print(json.dumps(q,ensure_ascii=False))
