PIX_OFICIAL = (
    "00020126580014br.gov.bcb.pix0136123e4567-e12b-12d1-a456-426655440000"
    "5204000053039865802BR5913Fulano de Tal6008BRASILIA62070503***63041D3D"
)


def _tlv(tag: str, valor: str) -> str:
    return f"{tag}{len(valor):02d}{valor}"


def montar_pix(chave=None, nome="LOJA EXEMPLO", cidade="SAO PAULO", url=None, valor=None):
    """Monta um Pix Copia e Cola válido para os testes."""
    from motor.pix import crc16_ccitt

    conta = _tlv("00", "br.gov.bcb.pix")
    if chave:
        conta += _tlv("01", chave)
    if url:
        conta += _tlv("25", url)
    corpo = _tlv("00", "01") + _tlv("26", conta) + _tlv("52", "0000") + _tlv("53", "986")
    if valor:
        corpo += _tlv("54", valor)
    corpo += _tlv("58", "BR") + _tlv("59", nome) + _tlv("60", cidade)
    corpo += _tlv("62", _tlv("05", "***"))
    corpo += "6304"
    return corpo + crc16_ccitt(corpo)
