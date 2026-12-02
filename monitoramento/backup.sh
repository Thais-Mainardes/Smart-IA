#!/bin/sh
# Backup diário do PostgreSQL (container "backup" do docker-compose).
# Guarda os últimos BACKUP_MANTER arquivos em /backups. Restaurar:
#   pg_restore --clean --if-exists -d "$DATABASE_URL" /backups/smart_stock-AAAAMMDD-HHMMSS.dump
set -eu
MANTER="${BACKUP_MANTER:-14}"
while true; do
  ARQUIVO="/backups/smart_stock-$(date +%Y%m%d-%H%M%S).dump"
  if pg_dump --format=custom --no-owner --file="$ARQUIVO" "$DATABASE_URL"; then
    echo "backup criado: $ARQUIVO"
    ls -1t /backups/smart_stock-*.dump | tail -n +$((MANTER + 1)) | xargs -r rm -f
  else
    echo "backup falhou" >&2
  fi
  sleep "${BACKUP_INTERVALO_SEGUNDOS:-86400}"
done
