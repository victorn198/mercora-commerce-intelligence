"""Short, decision-first narratives over the exact data already loaded by each page."""
from __future__ import annotations

import pandas as pd
from dash import html

from .components import format_currency, format_number, format_percent
from .i18n import translate


def _brief(question, headline, evidence, action, scope, lang):
    en = lang == "en"
    return html.Section([
        html.Span(question, className="decision-question"),
        html.H2(headline, className="decision-headline"),
        html.P(evidence, className="decision-evidence"),
        html.Details([
            html.Summary("How to investigate" if en else "Como investigar"),
            html.Dl([
                html.Dt("Next step" if en else "Próximo passo"), html.Dd(action),
                html.Dt("What this measures" if en else "O que este dado mede"), html.Dd(scope),
            ]),
        ], className="decision-details"),
    ], className="decision-brief", **{"aria-label": question})


def _day(day, en):
    return day.strftime("%m/%d/%Y" if en else "%d/%m/%Y")


def _month(day, en):
    names = ("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec" if en else
             "jan fev mar abr mai jun jul ago set out nov dez").split()
    return f"{names[day.month - 1]} {day.year}"


# Friendly labels for the source categories most often seen in the close.
# Raw keys still drive every query and drill.
_CATEGORY_LABELS = {
    "beleza_saude": ("Beleza e saúde", "Health and beauty"),
    "relogios_presentes": ("Relógios e presentes", "Watches and gifts"),
    "cama_mesa_banho": ("Cama, mesa e banho", "Bed, bath and table"),
    "esporte_lazer": ("Esporte e lazer", "Sports and leisure"),
    "informatica_acessorios": ("Informática e acessórios", "Computers and accessories"),
    "utilidades_domesticas": ("Utilidades domésticas", "Housewares"),
    "moveis_decoracao": ("Móveis e decoração", "Furniture and décor"),
    "bebes": ("Bebês", "Baby products"),
    "sem_categoria": ("Sem categoria", "Unclassified"),
}


def _category_name(raw, lang):
    if pd.isna(raw):
        raw = "sem_categoria"
    if raw in _CATEGORY_LABELS:
        return _CATEGORY_LABELS[raw][lang == "en"]
    return str(translate(raw, lang)).replace("_", " ").capitalize()


def _order_count(n, lang):
    if int(n) == 1:
        return "1 order" if lang == "en" else "1 pedido"
    return f"{format_number(n, lang)} {'orders' if lang == 'en' else 'pedidos'}"


def revenue_bridge(current, previous):
    """Symmetric arithmetic attribution: the two effects sum to the revenue change."""
    n1, n0 = current["orders"], previous["orders"]
    if not n1 or not n0:
        return None
    a1, a0 = current["revenue"] / n1, previous["revenue"] / n0
    return (n1 - n0) * (a1 + a0) / 2, (a1 - a0) * (n1 + n0) / 2


def _signed_cash(value, lang):
    return ("+" if value >= 0 else "−") + format_currency(abs(value), lang)


def command_brief(state, current, previous, lang="pt"):
    en = lang == "en"
    total, n = current["revenue"], current["orders"]
    question = "What changed in sales?" if en else "O que mudou nas vendas?"
    context = (
        f"{_day(state.start_date, en)} – {_day(state.as_of, en)} vs. "
        f"{_day(state.previous_start, en)} – {_day(state.previous_end, en)}. "
    )
    scope = context + (
        "Item revenue excludes freight. Order volume and average order value split the change arithmetically; they do not explain buyer behavior."
        if en else "A receita de itens exclui frete. Pedidos e ticket médio decompõem a variação por cálculo, sem explicar o comportamento de compra."
    )
    action = ("Explore revenue by category, then drill into the products behind that category."
              if en else "Compare as categorias em Receita e abra os produtos da categoria que mais pesa no resultado.")
    if not n:
        title = "No orders match this selection." if en else "Nenhum pedido corresponde a este recorte."
        evidence = ("There is no average order value to compare." if en else "Não há ticket médio para comparar.")
        action = "Clear a filter or widen the window." if en else "Retire um filtro ou amplie a janela."
    elif not total:
        title = (f"{_order_count(n, lang)}; no item revenue." if en
                 else f"{_order_count(n, lang)} sem receita de itens.")
        evidence = ("A purchase can have a recorded payment without generating item revenue."
                    if en else "Um pedido pode ter pagamento registrado sem gerar receita de itens.")
        action = ("Check the order status and payment mix before reading this as lost revenue."
                  if en else "Confira o status dos pedidos e o mix de pagamentos antes de interpretar o zero como perda.")
    elif previous["orders"] == 0:
        title = (f"{format_currency(total, lang)} in item revenue." if en
                 else f"{format_currency(total, lang)} em receita de itens.")
        evidence = ("The previous window had no matching orders, so a percentage change is not meaningful." if en
                    else "A janela anterior não teve pedidos nesse recorte. Não há base para uma variação percentual.")
    else:
        delta = total - previous["revenue"]
        money = format_currency(abs(delta), lang)
        if abs(delta) < 0.005:
            title = "Item revenue was unchanged." if en else "A receita de itens ficou estável."
        elif en:
            title = f"Item revenue {'rose' if delta > 0 else 'fell'} by {money}."
        else:
            title = f"A receita de itens {'subiu' if delta > 0 else 'caiu'} {money}."
        volume, ticket = revenue_bridge(current, previous)
        if abs(ticket) >= abs(volume):
            terms = (("AOV effect on revenue" if en else "Efeito do ticket na receita", ticket),
                     ("order-volume effect" if en else "efeito do volume de pedidos", volume))
        else:
            terms = (("Order-volume effect on revenue" if en else "Efeito do volume na receita", volume),
                     ("AOV effect" if en else "efeito do ticket médio", ticket))
        evidence = f"{terms[0][0]}: {_signed_cash(terms[0][1], lang)} · {terms[1][0]}: {_signed_cash(terms[1][1], lang)}."
    return _brief(question, title, evidence, action, scope, lang)


def revenue_brief(state, current, categories, lang="pt"):
    en = lang == "en"
    n, total = current["orders"], current["revenue"]
    question = "Which category accounts for the most sales?" if en else "Qual categoria mais pesa nas vendas?"
    scope = ("Share divides the category's item revenue by all item revenue in the filtered window, not just the visible categories. One order can appear in several categories."
             if en else "A participação usa toda a receita de itens do recorte, não só as categorias exibidas. Um pedido pode aparecer em mais de uma categoria.")
    action = ("Select a category to see its products; use the state chart to see whether the mix changes by region."
              if en else "Abra uma categoria para ver seus produtos. Depois selecione um estado para comparar o mix por região.")
    if not n or total <= 0 or categories.empty:
        title = (("No orders match this selection." if en else "Nenhum pedido corresponde a este recorte.") if not n else
                 (f"{_order_count(n, lang)}; no category share to rank." if en else f"{_order_count(n, lang)}. Não há participação por categoria para comparar."))
        evidence = ("There is no item-revenue denominator for this ranking." if en else "Falta receita de itens para calcular a participação.")
        action = "Change the period or clear a filter." if en else "Altere o período ou retire um filtro."
    else:
        row = categories.iloc[0]
        raw = row["dimension"]
        name = _category_name(raw, lang)
        share, value = format_percent(row["revenue"]/total, lang), format_currency(row["revenue"], lang)
        title = (f"{name} represents {share} of item revenue." if en else f"{name} responde por {share} da receita de itens.")
        n_orders = _order_count(row["orders"], lang)
        evidence = (f"{value} across {n_orders}. A category can lead on value without leading on volume." if en else
                    f"{value} em {n_orders}. Liderar em valor não significa liderar em quantidade de pedidos.")
    return _brief(question, title, evidence, action, scope, lang)


def retention_brief(state, current, cohorts, lang="pt"):
    en = lang == "en"
    active = int(current["active_customers"])
    returning = round(active * current["repeat_share"])
    question = "Who came back to buy?" if en else "Quem voltou a comprar?"
    if not active:
        title = "No active customers in this selection." if en else "Nenhum cliente ativo neste recorte."
    else:
        counts = f"{format_number(returning, lang)} {'of' if en else 'de'} {format_number(active, lang)}"
        title = (f"{counts} active customers had bought before this window." if en else
                 f"{counts} clientes ativos já tinham comprado antes da janela.")
    # Only use a cohort once its complete following calendar month is observed.
    cutoff = pd.Timestamp(state.as_of)
    if not cohorts.empty:
        month = pd.to_datetime(cohorts["cohort_month"]).dt.to_period("M")
        m1_end = (month + 1).dt.to_timestamp("M")
        complete = cohorts[(cohorts["month_number"] == 1) & (m1_end <= cutoff)].sort_values("cohort_month")
    else:
        complete = cohorts
    if complete.empty:
        evidence = ("No complete first follow-up month is available yet." if en else
                    "Ainda não há uma coorte com o primeiro mês de acompanhamento completo.")
    else:
        row = complete.iloc[-1]
        first = pd.Timestamp(row["cohort_month"])
        following = first + pd.offsets.MonthBegin(1)
        numerator, denominator = format_number(row["active_customers"], lang), format_number(row["cohort_customers"], lang)
        share = f"{row['retention_rate']:.2%}"
        if not en:
            share = share.replace(".", ",")
        evidence = (f"Across all customers: {numerator} of {denominator} first-time buyers in {_month(first,en)} bought again in {_month(following,en)} ({share})."
                    if en else f"Na base completa: {numerator} de {denominator} clientes que estrearam em {_month(first,en)} voltaram em {_month(following,en)} ({share}).")
    action = ("Compare M1 across completed cohorts, not M0. M0 includes everyone by definition." if en else
              "Compare o M1 entre coortes com acompanhamento completo, não o M0. O M0 inclui todos por definição.")
    scope = ("The headline follows the window and filters. Cohorts use purchase history through the selected date, excluding canceled and unavailable orders. A blank future month is not zero."
             if en else "O destaque segue a janela e os filtros. As coortes usam o histórico até a data escolhida, sem pedidos cancelados ou indisponíveis. Um mês futuro em branco não vale zero.")
    return _brief(question, title, evidence, action, scope, lang)


def customer_brief(state, lang="pt"):
    en = lang == "en"
    return _brief(
        "What is behind this customer's segment?" if en else "O que explica o segmento deste cliente?",
        "A large order is not a second purchase." if en else "Um pedido de valor alto não é uma recompra.",
        (f"Compare order dates and item values through {_day(state.as_of, en)}. The history uses a pseudonymous ID."
         if en else f"Compare datas e valores por pedido até {_day(state.as_of, en)}. O histórico usa um identificador pseudônimo."),
        ("Search by ID and check whether value comes from a single purchase or several orders. Look at the time until the second purchase."
         if en else "Busque pelo ID e confira se o valor vem de uma compra ou de várias. Veja o intervalo até o segundo pedido."),
        ("Recency, frequency and spend describe observed orders, not intent or a prediction. Window and dimension filters do not narrow customer history."
         if en else "Recência, frequência e valor descrevem pedidos observados, não intenção nem previsão. Janela e filtros de dimensão não restringem o histórico."),
        lang)


def customer_readout(orders, lang="pt"):
    """Interpret the selected customer's observed orders; no new data access."""
    en = lang == "en"
    n = len(orders)
    # Use the same raw order values as the detail table, not its rounded display.
    value = float(orders["item_revenue"].sum()) if n else 0
    amount = format_currency(value, lang)
    if not n:
        message = "No eligible orders by this date." if en else "Nenhum pedido elegível até esta data."
    elif n == 1:
        message = (f"{amount} in item revenue came from a single purchase. No second order appears by the selected date." if en else
                   f"{amount} em receita de itens vieram de uma única compra. Não há segundo pedido até a data escolhida.")
    else:
        dates = pd.to_datetime(orders["purchase_date"]).dropna().sort_values().dt.normalize()
        days = (dates.iloc[1] - dates.iloc[0]).days if len(dates) >= 2 else None
        timing = ""
        if pd.notna(days):
            days = int(days)
            if days == 0:
                timing = (" The first two were placed on the same calendar day." if en else
                          " Os dois primeiros foram feitos no mesmo dia.")
            else:
                unit = ("day" if days == 1 else "days") if en else ("dia" if days == 1 else "dias")
                timing = (f" The second came {days} {unit} after the first." if en else
                          f" O segundo veio {days} {unit} após o primeiro.")
        if value > 0:
            share = format_percent(float(orders["item_revenue"].max()) / value, lang)
            message = (f"{_order_count(n, lang)}. The largest accounted for {share} of item revenue." if en else
                       f"{_order_count(n, lang)}. O maior respondeu por {share} da receita de itens.")
        else:
            message = (f"{_order_count(n, lang)}, with no item revenue." if en else
                       f"{_order_count(n, lang)}, sem receita de itens.")
        message += timing
    return html.P(message, className="decision-evidence customer-readout")


def trust_brief(quality, metadata, lang="pt"):
    en = lang == "en"
    checks = quality.get("checks") or {}
    n_ok = sum(value is True for value in checks.values())
    n, status = len(checks), quality.get("status")
    if not n:
        title = "No verification report is available." if en else "Não há relatório de verificação disponível."
    elif n_ok == n and status == "passed":
        title = (f"{n_ok}/{n} snapshot checks passed." if en else f"{n_ok}/{n} verificações da base passaram.")
    elif n_ok < n or status == "failed":
        title = (f"Snapshot verification failed: {n_ok}/{n} checks passed." if en else f"A verificação falhou: {n_ok}/{n} testes passaram.")
    else:
        title = (f"{n_ok}/{n} checks passed; overall status unconfirmed." if en else f"{n_ok}/{n} testes passaram; status geral não confirmado.")
    end = _day(pd.Timestamp(metadata["analysis_end_date"]), en)
    return _brief("What can these figures support?" if en else "Até onde dá para confiar nos números?",
                  title,
                  (f"The Olist snapshot ends on {end}. Item revenue excludes freight; recorded payments measure something different."
                   if en else f"O histórico da Olist termina em {end}. A receita dos itens exclui frete; pagamentos registrados medem outra coisa."),
                  ("Check the formula, denominator and source before quoting a KPI. Review any failed checks before using the figures."
                   if en else "Confira fórmula, denominador e fonte antes de citar um indicador. Se um teste falhou, revise-o antes de usar os números."),
                  ("Checks cover the published snapshot, not a live store. Delivery and review data show final outcomes, not what staff knew on the purchase date."
                   if en else "Os testes cobrem a base publicada, não uma loja ao vivo. Entregas e avaliações mostram os desfechos finais, não o que se sabia no dia da compra."),
                  lang)
