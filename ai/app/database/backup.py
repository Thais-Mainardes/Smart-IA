# ==========================================
# SMART STOCK MANAGER — backup do banco
# ==========================================
#
# SQLite: cópia consistente com a API de backup do sqlite3 (pode rodar com o sistema ligado).
# PostgreSQL: pg_dump (formato custom, restaurável com pg_restore).
#
# Os arquivos vão para ai/backups/ (ou BACKUP_DIR) e são mantidos os últimos BACKUP_MANTER (14).
# Com o servidor ligado, um backup é feito por dia automaticamente (BACKUP_AUTOMATICO=false desliga).

import os
import shutil
import sqlite3
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path

from app.database.conexao import eh_postgres

PASTA_PADRAO = Path(__file__).resolve().parents[2] / "backups"
INTERVALO_SEGUNDOS = 24 * 60 * 60


def pasta_backups():
    return Path(os.getenv("BACKUP_DIR") or PASTA_PADRAO)


def listar(pasta=None):
    pasta = Path(pasta or pasta_backups())
    if not pasta.exists():
        return []
    arquivos = sorted((p for p in pasta.glob("smart_stock-*") if p.is_file()), reverse=True)
    return [{
        "arquivo": p.name,
        "tamanho_kb": round(p.stat().st_size / 1024, 1),
        "criado_em": datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
    } for p in arquivos]


def fazer_backup(destino_banco, pasta=None, manter=None):
    """Faz um backup agora e apaga os mais antigos. Retorna o caminho do arquivo."""
    pasta = Path(pasta or pasta_backups())
    pasta.mkdir(parents=True, exist_ok=True)
    manter = int(manter or os.getenv("BACKUP_MANTER", "14"))
    carimbo = datetime.now().strftime("%Y%m%d-%H%M%S")

    if eh_postgres(destino_banco):
        if not shutil.which("pg_dump"):
            raise RuntimeError("pg_dump não encontrado. Instale o cliente do PostgreSQL para fazer backup.")
        arquivo = pasta / f"smart_stock-{carimbo}.dump"
        subprocess.run(["pg_dump", "--format=custom", "--no-owner", f"--file={arquivo}", str(destino_banco)],
                       check=True, capture_output=True, timeout=600)
    else:
        arquivo = pasta / f"smart_stock-{carimbo}.db"
        origem = sqlite3.connect(destino_banco)
        copia = sqlite3.connect(arquivo)
        try:
            with copia:
                origem.backup(copia)
        finally:
            copia.close()
            origem.close()

    antigos = sorted((p for p in pasta.glob("smart_stock-*") if p.is_file()), reverse=True)[manter:]
    for velho in antigos:
        velho.unlink()

    return arquivo


def iniciar_automatico(destino_banco):
    """Backup diário em segundo plano enquanto o servidor estiver ligado."""
    if os.getenv("BACKUP_AUTOMATICO", "true").lower() != "true":
        return None

    def rotina():
        while True:
            try:
                ultimos = listar()
                ultimo = datetime.strptime(ultimos[0]["criado_em"], "%Y-%m-%d %H:%M:%S") if ultimos else None
                if ultimo is None or (datetime.now() - ultimo).total_seconds() >= INTERVALO_SEGUNDOS:
                    caminho = fazer_backup(destino_banco)
                    print(f"  Backup automático: {caminho.name}")
            except Exception as erro:  # o backup nunca derruba o sistema
                print(f"  Aviso: backup automático falhou ({erro})")
            time.sleep(60 * 60)

    tarefa = threading.Thread(target=rotina, name="backup-automatico", daemon=True)
    tarefa.start()
    return tarefa
