#!/usr/bin/env bash
#
# Backup automático do Postgres (S11-04).
#
# Gera um dump comprimido com timestamp e remove backups mais antigos que
# BACKUP_RETENCAO_DIAS. Pensado para rodar via cron (ex.: diariamente):
#
#   0 3 * * * /caminho/pet-back/scripts/backup_postgres.sh >> /var/log/pet-backup.log 2>&1
#
# Variáveis (com valores padrão de desenvolvimento):
#   DB_NAME, DB_USER, DB_HOST, DB_PORT, PGPASSWORD
#   BACKUP_DIR (destino), BACKUP_RETENCAO_DIAS (padrão 14)
#
set -euo pipefail

DB_NAME="${DB_NAME:-petdb}"
DB_USER="${DB_USER:-petuser}"
DB_HOST="${DB_HOST:-localhost}"
DB_PORT="${DB_PORT:-5432}"
BACKUP_DIR="${BACKUP_DIR:-./backups}"
BACKUP_RETENCAO_DIAS="${BACKUP_RETENCAO_DIAS:-14}"

mkdir -p "$BACKUP_DIR"

TIMESTAMP="$(date +%Y%m%d-%H%M%S)"
ARQUIVO="$BACKUP_DIR/${DB_NAME}-${TIMESTAMP}.sql.gz"

echo "[$(date -Is)] Iniciando backup de $DB_NAME -> $ARQUIVO"

# --clean --if-exists facilita o restore (dropa objetos antes de recriar).
pg_dump \
  --host="$DB_HOST" \
  --port="$DB_PORT" \
  --username="$DB_USER" \
  --clean --if-exists --no-owner \
  "$DB_NAME" | gzip > "$ARQUIVO"

echo "[$(date -Is)] Backup concluído ($(du -h "$ARQUIVO" | cut -f1))."

# Remove backups antigos (retenção).
find "$BACKUP_DIR" -name "${DB_NAME}-*.sql.gz" -type f \
  -mtime +"$BACKUP_RETENCAO_DIAS" -print -delete

echo "[$(date -Is)] Retenção aplicada (> ${BACKUP_RETENCAO_DIAS} dias removidos)."

# Restore (referência):
#   gunzip -c arquivo.sql.gz | psql --host=$DB_HOST --username=$DB_USER $DB_NAME
