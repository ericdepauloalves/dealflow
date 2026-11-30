"""Geração do texto de uma oferta para publicação (independente do canal)."""
from decimal import Decimal

from app.models import Offer


def format_money(value: Decimal, currency: str) -> str:
    if currency == "BRL":
        # 1,234.50 -> 1.234,50
        text = "{:,.2f}".format(value).replace(",", "#").replace(".", ",").replace("#", ".")
        return "R$ " + text
    return currency + " " + "{:,.2f}".format(value)


def render_offer_text(offer: Offer, stats: dict | None = None) -> str:
    """Monta o texto do post. `stats` (opcional) vem de price_stats e habilita a linha de menor preço."""
    lines = ["🔥 " + offer.title, ""]

    if offer.current_price is not None:
        price_line = "💰 " + format_money(offer.current_price, offer.currency)
        extras = []
        if offer.previous_price is not None:
            extras.append("de " + format_money(offer.previous_price, offer.currency))
        discount = offer.discount_percent
        if discount is not None and discount > 0:
            extras.append("-" + format(discount, "g") + "%")
        if extras:
            price_line += " (" + " · ".join(extras) + ")"
        lines.append(price_line)

    # Só afirmamos "menor preço" quando o histórico tem pelo menos 2 preços registrados.
    if stats and stats.get("is_lowest_price") and stats.get("observations", 0) >= 2:
        lines.append("📉 Menor preço que registramos em " + str(stats["days"]) + " dias")

    if offer.coupon:
        lines.append("🎟️ Cupom: " + offer.coupon)

    lines.append("🔗 " + (offer.affiliate_url or offer.product_url))

    if offer.affiliate_url:
        lines.extend(["", "📢 Publicidade: link de afiliado (posso receber comissão)."])

    return "\n".join(lines)
