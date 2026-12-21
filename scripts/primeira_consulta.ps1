$ErrorActionPreference = 'Stop'
Push-Location (Split-Path $PSScriptRoot -Parent)
try {
    Get-Content -Raw -Encoding UTF8 database/queries.sql |
        docker compose exec -T mysql sh -c 'MYSQL_PWD="$MYSQL_PASSWORD" mysql --default-character-set=utf8mb4 -u "$MYSQL_USER" -D "$MYSQL_DATABASE" --table'
    if ($LASTEXITCODE -ne 0) { throw 'Nao foi possivel executar a consulta no MySQL.' }
} finally {
    Pop-Location
}
