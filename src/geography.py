"""Recorte didatico de Porto Alegre/RS. UBS ficticias, sem vinculo com CNES.

Nomes territoriais inspirados na Prefeitura de Porto Alegre. As associacoes
abaixo sao uma simplificacao para demonstracao, nao cadastro oficial de cobertura.
https://prefeitura.poa.br/cms/conselhos-distritais-de-saude
https://prefeitura.poa.br/carta-de-servicos/subprefeituras
"""


def synthetic_units():
    locations = [
        ('Centro', 'Centro Histórico'), ('Centro', 'Cidade Baixa'), ('Centro', 'Bom Fim'),
        ('Partenon', 'Partenon'), ('Partenon', 'Santo Antônio'), ('Partenon', 'São José'),
        ('Lomba do Pinheiro', 'Lomba do Pinheiro'),
        ('Lomba do Pinheiro', 'Lomba do Pinheiro'),
        ('Lomba do Pinheiro', 'Lomba do Pinheiro'),
        ('Restinga', 'Restinga'), ('Restinga', 'Restinga'), ('Restinga', 'Restinga'),
    ]
    return [dict(id_ubs=i, nome=f'UBS Escola {bairro} {i:02} (fictícia)',
                 distrito_sanitario=district, bairro=bairro)
            for i, (district, bairro) in enumerate(locations, start=1)]
