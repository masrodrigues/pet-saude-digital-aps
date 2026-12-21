"""Configuracao por variaveis de ambiente (sem credenciais no codigo)."""
import os

from sqlalchemy import URL


def database_url():
    return URL.create(
        'mysql+pymysql',
        username=os.environ.get('MYSQL_USER', 'pet_app'),
        password=os.environ['MYSQL_PASSWORD'],
        host=os.environ.get('MYSQL_HOST', '127.0.0.1'),
        port=int(os.environ.get('MYSQL_PORT', '3306')),
        database=os.environ.get('MYSQL_DATABASE', 'pet_saude_puerperio'),
        query={'charset': 'utf8mb4'},
    )
