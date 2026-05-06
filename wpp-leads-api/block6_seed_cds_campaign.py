from datetime import UTC, datetime
from uuid import uuid4

from app.database.sqlite import get_connection, init_db


CAMPAIGN_NAME = "CDS Campanha MetaAds - Processo"


def now_utc() -> str:
    return datetime.now(UTC).isoformat()


def get_or_create_campaign() -> str:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT campaign_id
            FROM campaigns
            WHERE name = ?
            """,
            (CAMPAIGN_NAME,),
        ).fetchone()

        if row:
            return row["campaign_id"]

        campaign_id = str(uuid4())

        connection.execute(
            """
            INSERT INTO campaigns (
                campaign_id,
                name,
                description,
                status,
                created_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                campaign_id,
                CAMPAIGN_NAME,
                "Régua de follow-up para leads de Meta Ads sobre organização de processos.",
                "draft",
                now_utc(),
            ),
        )

        connection.commit()
        return campaign_id


def clear_campaign_children(campaign_id: str) -> None:
    with get_connection() as connection:
        connection.execute(
            "DELETE FROM campaign_steps WHERE campaign_id = ?",
            (campaign_id,),
        )
        connection.execute(
            "DELETE FROM reply_rules WHERE campaign_id = ?",
            (campaign_id,),
        )
        connection.commit()


def insert_step(
    campaign_id: str,
    step_code: str,
    step_order: int,
    delay_minutes: int,
    message_variant: str | None,
    message_text: str,
    channel: str = "whatsapp",
) -> None:
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO campaign_steps (
                step_id,
                campaign_id,
                step_code,
                step_order,
                delay_minutes,
                message_variant,
                message_text,
                channel,
                status,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid4()),
                campaign_id,
                step_code,
                step_order,
                delay_minutes,
                message_variant,
                message_text,
                channel,
                "active",
                now_utc(),
            ),
        )
        connection.commit()


def insert_reply_rule(
    campaign_id: str,
    intent_name: str,
    keywords: list[str],
    reply_text: str,
    next_action: str | None = None,
) -> None:
    import json

    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO reply_rules (
                reply_rule_id,
                campaign_id,
                intent_name,
                keywords_json,
                reply_text,
                next_action,
                status,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid4()),
                campaign_id,
                intent_name,
                json.dumps(keywords, ensure_ascii=False),
                reply_text,
                next_action,
                "active",
                now_utc(),
            ),
        )
        connection.commit()


def seed_steps(campaign_id: str) -> None:
    steps = [
        {
            "step_code": "D1_5MIN_V1",
            "step_order": 1,
            "delay_minutes": 5,
            "message_variant": "V1",
            "message_text": """Fala, {{nome}}! Tudo bem?

Vi que você entrou pelo anúncio sobre organização de processos.

Hoje vocês usam mais planilhas ou já têm algum sistema rodando aí?""",
        },
        {
            "step_code": "D1_5MIN_V2",
            "step_order": 2,
            "delay_minutes": 5,
            "message_variant": "V2",
            "message_text": """Fala, {{nome}}! Tudo bem?

Normalmente quando a empresa cresce usando planilha, começam a aparecer 3 coisas:

- retrabalho
- falta de controle
- dificuldade pra tomar decisão

Isso acontece aí também ou ainda está tranquilo?""",
        },
        {
            "step_code": "D1_5MIN_V3",
            "step_order": 3,
            "delay_minutes": 5,
            "message_variant": "V3",
            "message_text": """Fala, {{nome}}!

Uma coisa que vejo bastante:

empresa começa com planilha → cresce → começa a perder controle e ter retrabalho.

Normalmente aparecem 3 problemas:

- dados espalhados
- dificuldade de visualizar tudo
- decisões mais lentas

Isso já acontece aí ou ainda está sob controle?""",
        },
        {
            "step_code": "D1_REFORCO_V1",
            "step_order": 4,
            "delay_minutes": 1440,
            "message_variant": "V1",
            "message_text": """Fala, {{nome}}! Passando aqui pra não deixar você no vácuo.

Conseguiu ver minha mensagem?

Queria entender rapidinho como vocês controlam isso hoje.""",
        },
        {
            "step_code": "D1_REFORCO_V2",
            "step_order": 5,
            "delay_minutes": 1440,
            "message_variant": "V2",
            "message_text": """O que mais vejo é:

dados espalhados + pouca visibilidade = decisão lenta e erro manual.

Quando organiza isso, muda completamente a gestão.""",
        },
        {
            "step_code": "D1_REFORCO_V3",
            "step_order": 6,
            "delay_minutes": 1440,
            "message_variant": "V3",
            "message_text": """Recentemente ajudamos uma empresa que estava exatamente assim.

Tudo em planilhas, pouca visibilidade e muito retrabalho.

Quando organizamos e centralizamos os dados, eles passaram a ter controle real da operação e tomar decisão com muito mais segurança.

Não foi algo complexo — foi estrutura.""",
        },
        {
            "step_code": "D2_48H_V1",
            "step_order": 7,
            "delay_minutes": 2880,
            "message_variant": "V1",
            "message_text": """Uma coisa que vejo bastante:

empresa começa com planilha → cresce → perde controle.

Aí começam 3 problemas:

- retrabalho
- falta de visibilidade
- decisão mais lenta

Isso já acontece aí ou ainda está tranquilo?""",
        },
        {
            "step_code": "D2_48H_V2",
            "step_order": 8,
            "delay_minutes": 2880,
            "message_variant": "V2",
            "message_text": """Recentemente ajudamos uma empresa que tinha tudo em planilhas e pouca visão dos números.

Só de centralizar e automatizar, eles ganharam controle e começaram a tomar decisão com muito mais segurança.""",
        },
        {
            "step_code": "D2_48H_V3",
            "step_order": 9,
            "delay_minutes": 2880,
            "message_variant": "V3",
            "message_text": """O que fazemos normalmente é bem direto:

primeiro entendemos o cenário, sem compromisso
depois desenhamos a melhor solução
e só então partimos pra execução

Nada genérico — sempre adaptado ao que faz sentido pro cliente.""",
        },
        {
            "step_code": "D4_DIAGNOSTICO_V1",
            "step_order": 10,
            "delay_minutes": 5760,
            "message_variant": "V1",
            "message_text": """Recentemente ajudamos uma empresa assim.

Tudo em planilhas, pouca visibilidade.

Quando organizamos os dados, eles passaram a ter controle real da operação.

Não foi algo complexo — foi estrutura.""",
        },
        {
            "step_code": "D4_DIAGNOSTICO_V2",
            "step_order": 11,
            "delay_minutes": 5760,
            "message_variant": "V2",
            "message_text": """Nosso trabalho normalmente começa com um diagnóstico simples do cenário.

Depois desenhamos a melhor estrutura e só então pensamos em desenvolver algo.

Nada engessado — sempre adaptado ao que a empresa realmente precisa.""",
        },
        {
            "step_code": "D4_CONVITE_V3",
            "step_order": 12,
            "delay_minutes": 5760,
            "message_variant": "V3",
            "message_text": """Se fizer sentido pra você, podemos bater um papo rápido, 15min, só pra entender teu cenário.

Mesmo que você não feche nada, já sai com uma visão mais clara do que pode melhorar aí.""",
        },
        {
            "step_code": "D6_CONVITE_LEVE",
            "step_order": 13,
            "delay_minutes": 8640,
            "message_variant": None,
            "message_text": """Se fizer sentido, posso te explicar como isso funcionaria no teu caso.

Sem compromisso mesmo — só pra te dar uma direção.""",
        },
        {
            "step_code": "D8_ENCERRAMENTO",
            "step_order": 14,
            "delay_minutes": 11520,
            "message_variant": None,
            "message_text": """{{nome}}, vou encerrar por aqui pra não ficar te incomodando.

Se ainda fizer sentido organizar isso aí, me chama.""",
        },
        {
            "step_code": "D9_EMAIL_CONTEUDO",
            "step_order": 15,
            "delay_minutes": 12960,
            "message_variant": None,
            "channel": "email",
            "message_text": """Entrega via e-mail de conteúdo educativo sobre organização de processos digitais pela CDS.""",
        },
    ]

    for step in steps:
        insert_step(
            campaign_id=campaign_id,
            step_code=step["step_code"],
            step_order=step["step_order"],
            delay_minutes=step["delay_minutes"],
            message_variant=step.get("message_variant"),
            message_text=step["message_text"],
            channel=step.get("channel", "whatsapp"),
        )


def seed_reply_rules(campaign_id: str) -> None:
    rules = [
        {
            "intent_name": "usa_planilha",
            "keywords": [
                "planilha",
                "planilhas",
                "excel",
                "google sheets",
                "whatsapp",
                "manual",
                "controle manual",
            ],
            "reply_text": """Boa, perfeito.

Hoje normalmente o controle fica em uma planilha só ou já virou várias espalhadas?

E mais de uma pessoa mexe nelas aí?""",
            "next_action": "qualificar_cenario",
        },
        {
            "intent_name": "varias_planilhas",
            "keywords": [
                "várias planilhas",
                "varias planilhas",
                "muita planilha",
                "espalhado",
                "mais gente mexe",
            ],
            "reply_text": """Então você já está exatamente no ponto onde começa a dar problema de controle.

Normalmente aí começam erros, retrabalho e dificuldade pra enxergar o todo.

Se fizer sentido, posso te mostrar como a gente organiza isso de forma simples no teu caso.

Podemos ver isso rápido em 15min essa semana?""",
            "next_action": "chamar_reuniao",
        },
        {
            "intent_name": "depende_as_vezes",
            "keywords": [
                "depende",
                "às vezes",
                "as vezes",
                "não muito",
                "nao muito",
                "ainda não",
                "ainda nao",
            ],
            "reply_text": """Entendi.

Mesmo quando ainda não está crítico, normalmente já começa a dar alguns sinais.

Tipo:

- retrabalho
- dificuldade pra achar informação
- depender muito de alguém específico

Algo disso já acontece aí?""",
            "next_action": "qualificar_dor",
        },
        {
            "intent_name": "ja_tem_sistema",
            "keywords": [
                "temos sistema",
                "já temos sistema",
                "ja temos sistema",
                "uso sistema",
                "erp",
                "crm",
                "sistema próprio",
                "sistema proprio",
            ],
            "reply_text": """Boa, top.

E ele atende bem hoje ou vocês ainda fazem muita coisa por fora, tipo planilha ou controle paralelo?""",
            "next_action": "qualificar_sistema",
        },
        {
            "intent_name": "sistema_com_planilha_paralela",
            "keywords": [
                "por fora",
                "controle paralelo",
                "planilha por fora",
                "sistema não atende",
                "sistema nao atende",
            ],
            "reply_text": """Perfeito, isso é bem comum.

Normalmente o sistema cobre uma parte, mas o operacional acaba indo pra planilha.

É exatamente aí que a gente entra — organizando e integrando isso melhor.

Se fizer sentido, posso te mostrar como isso ficaria no teu caso.

Podemos ver isso rápido em 15min?""",
            "next_action": "chamar_reuniao",
        },
        {
            "intent_name": "nao_tenho_interesse",
            "keywords": [
                "não tenho interesse",
                "nao tenho interesse",
                "sem interesse",
                "não quero",
                "nao quero",
                "agora não",
                "agora nao",
            ],
            "reply_text": """Tranquilo, faz sentido.

Só por curiosidade: hoje isso ainda não é prioridade ou já está funcionando bem aí?""",
            "next_action": "entender_objeção",
        },
        {
            "intent_name": "quanto_custa",
            "keywords": [
                "quanto custa",
                "preço",
                "preco",
                "valor",
                "investimento",
                "orçamento",
                "orcamento",
            ],
            "reply_text": """Depende bastante do cenário, porque cada operação é diferente.

Tem casos simples que resolvemos rápido e outros mais estruturados.

Se quiser, posso entender rapidinho como está aí e te dar uma noção mais realista.

Leva 15min no máximo.""",
            "next_action": "chamar_reuniao",
        },
        {
            "intent_name": "aceita_reuniao",
            "keywords": [
                "sim",
                "pode ser",
                "vamos",
                "bora",
                "quero",
                "tenho interesse",
                "me chama",
            ],
            "reply_text": """Podemos ver isso rápido em 15min.

Você prefere começo da semana ou mais pro final?

Tenho um horário amanhã e outro na quinta. Qual fica melhor pra você?""",
            "next_action": "agendar_reuniao",
        },
    ]

    for rule in rules:
        insert_reply_rule(
            campaign_id=campaign_id,
            intent_name=rule["intent_name"],
            keywords=rule["keywords"],
            reply_text=rule["reply_text"],
            next_action=rule["next_action"],
        )


def main() -> None:
    init_db()

    campaign_id = get_or_create_campaign()

    clear_campaign_children(campaign_id)
    seed_steps(campaign_id)
    seed_reply_rules(campaign_id)

    print("Campanha CDS carregada com sucesso.")
    print(f"campaign_id: {campaign_id}")
    print("Steps criados: 15")
    print("Reply rules criadas: 8")


if __name__ == "__main__":
    main()