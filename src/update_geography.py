"""Atualiza somente os rotulos das 12 UBS sinteticas existentes, em transacao."""
from sqlalchemy import text
from src.db_connector import get_engine
from src.geography import synthetic_units


def main():
    engine = get_engine()
    try:
        with engine.begin() as connection:
            current = connection.execute(text('SELECT id_ubs, nome FROM UBS ORDER BY id_ubs FOR UPDATE')).mappings().all()
            target = synthetic_units()
            if [row['id_ubs'] for row in current] != [row['id_ubs'] for row in target]:
                raise ValueError('Cadastro diferente das 12 UBS de demonstracao; nenhuma alteracao aplicada.')
            for before, after in zip(current, target):
                if before['nome'] not in (f"UBS Sintética {before['id_ubs']:02}", after['nome']):
                    raise ValueError('UBS com nome personalizado; nenhuma alteracao aplicada.')
            connection.execute(text('UPDATE UBS SET nome=:nome, distrito_sanitario=:distrito_sanitario, bairro=:bairro WHERE id_ubs=:id_ubs'), target)
        print('12 UBS atualizadas para o recorte ficticio de Porto Alegre/RS. IDs e atendimentos preservados.')
    finally:
        engine.dispose()


if __name__ == '__main__':
    main()
