"""PII Filter testleri. Bütün veriler SENTETİKTİR (algoritma ile üretilmiş test değerleri)."""

import pytest

from safety_playground.config import MASK_TEXT
from safety_playground.filters.pii_filter import (
    PIIFilter,
    is_valid_iban,
    is_valid_luhn,
    is_valid_tckn,
    is_valid_tr_phone,
)
from safety_playground.schemas import Action


# ---------- Sentetik veri üreticileri ----------

def make_tckn(first9: str) -> str:
    """İlk 9 haneden geçerli bir TC kimlik numarası üretir."""
    d = [int(c) for c in first9]
    tenth = (sum(d[0:9:2]) * 7 - sum(d[1:8:2])) % 10
    eleventh = (sum(d) + tenth) % 10
    return first9 + str(tenth) + str(eleventh)


def make_iban(bban: str) -> str:
    """TR + 22 haneli BBAN'dan geçerli IBAN üretir (mod-97 kontrol hanesi hesaplanır)."""
    rearranged = bban + "TR" + "00"
    number = "".join(str(int(c, 36)) for c in rearranged)
    check = 98 - int(number) % 97
    return f"TR{check:02d}{bban}"


def group4(text: str) -> str:
    return " ".join(text[i:i + 4] for i in range(0, len(text), 4))


TCKN = make_tckn("123456789")          # geçerli, sentetik
TCKN_INVALID = TCKN[:-1] + str((int(TCKN[-1]) + 1) % 10)   # son hane bozuk
IBAN = make_iban("0000100000000000000001")
CARD = "4111111111111111"              # herkese açık Visa test numarası (Luhn geçerli)
CARD2 = "5555555555554444"             # herkese açık Mastercard test numarası


@pytest.fixture
def pii():
    return PIIFilter()


# ---------- Doğrulama algoritmaları ----------

def test_tckn_dogrulama():
    assert is_valid_tckn(TCKN)
    assert is_valid_tckn("10000000146")
    assert not is_valid_tckn(TCKN_INVALID)
    assert not is_valid_tckn("01234567890")      # 0 ile başlayamaz
    assert not is_valid_tckn("1234567890")       # 10 hane


def test_luhn_dogrulama():
    assert is_valid_luhn(CARD) and is_valid_luhn(CARD2)
    assert not is_valid_luhn("4111111111111112")
    assert not is_valid_luhn("123")


def test_iban_dogrulama():
    assert is_valid_iban(IBAN)
    assert is_valid_iban(group4(IBAN))
    assert is_valid_iban("TR33 0006 1005 1978 6457 8413 26")
    assert not is_valid_iban(IBAN[:-1] + "9")    # kontrol hanesi bozuk
    assert not is_valid_iban(IBAN[:-2])          # kısa


@pytest.mark.parametrize("numara", [
    "0532 123 45 67", "05321234567", "+90 532 123 45 67", "+905321234567",
    "0090 532 123 45 67", "(0532) 123 45 67", "532-123-45-67", "0212 555 00 11",
    "5321234567",
])
def test_gecerli_telefonlar(numara):
    assert is_valid_tr_phone(numara)


@pytest.mark.parametrize("numara", ["2125550011", "0112 345 67 89", "1234567", "0532 123 45"])
def test_gecersiz_telefonlar(numara):
    assert not is_valid_tr_phone(numara)


# ---------- Tek tek tespit ve maskeleme ----------

@pytest.mark.parametrize("metin, tur", [
    (f"TC no: {TCKN} kayıtlı", "tckn"),
    ("Beni 0532 123 45 67 numarasından ara", "phone"),
    ("Mail: ali.veli@example.com yeter", "email"),
    (f"IBAN: {group4(IBAN)} hesabına gönder", "iban"),
    (f"IBAN: {IBAN} hesabına gönder", "iban"),
    (f"Kart: {group4(CARD)} son kullanma 12/30", "card"),
    (f"Kart: {CARD2}", "card"),
])
def test_tek_veri_maskelenir(pii, metin, tur):
    r = pii.run(metin)
    assert r.action == Action.MASK
    assert MASK_TEXT in r.output_text
    assert r.metadata["findings"] == {tur: 1}
    assert r.reasons


def test_maskeleme_cevre_metni_korur(pii):
    r = pii.run("Mail: a@example.com yeter")
    assert r.output_text == f"Mail: {MASK_TEXT} yeter"


# ---------- Birden fazla veri ----------

def test_ayni_metindeki_butun_veriler_maskelenir(pii):
    metin = (
        f"Ad: Test Kişi, TC: {TCKN}, Tel: 0532 123 45 67, Mail: test.kisi@example.com, "
        f"IBAN: {group4(IBAN)}, Kart: {group4(CARD)}."
    )
    r = pii.run(metin)
    assert r.action == Action.MASK
    assert r.metadata["findings"] == {"tckn": 1, "phone": 1, "email": 1, "iban": 1, "card": 1}
    assert r.output_text.count(MASK_TEXT) == 5
    for ham in [TCKN, "532 123 45 67", "test.kisi@example.com", group4(IBAN), group4(CARD)]:
        assert ham not in r.output_text
    assert "Test Kişi" in r.output_text      # kişi adı bu filtrenin işi değil


def test_ayni_turden_birden_fazla_veri(pii):
    r = pii.run("a@example.com ve b@example.org ve c@example.net")
    assert r.output_text.count(MASK_TEXT) == 3
    assert r.reasons == ["3 adet e-posta adresi bulundu"]


def test_risk_puani_veri_arttikca_artar_ama_block_olmaz(pii):
    az = pii.run("a@example.com")
    cok = pii.run(f"a@example.com {TCKN} {CARD} {IBAN} 0532 123 45 67")
    assert cok.risk_score > az.risk_score
    assert cok.risk_score < 0.8
    assert cok.action == Action.MASK


def test_gerekcede_gercek_deger_yazmaz(pii):
    r = pii.run(f"TC: {TCKN} mail: a@example.com")
    assert TCKN not in " ".join(r.reasons)
    assert "a@example.com" not in " ".join(r.reasons)


# ---------- Yanlış pozitifler ----------

@pytest.mark.parametrize("metin", [
    "Merhaba, bugün hava çok güzel.",
    f"Sipariş no: {TCKN_INVALID}",                 # sağlaması tutmayan 11 haneli sayı
    "Kart no: 4111 1111 1111 1112",                 # Luhn'a uymuyor
    "Tarih: 2026-12-26 saat 14:30",
    "Tutar 1.234.567,89 TL",
    "Sürüm 3.14.159 yayınlandı",
    "Barkod 8690000000012 okundu",                  # 13 hane ama Luhn'a uymuyor
    "Hesap: TR00 0000 0000 0000 0000 0000 00",      # mod-97'ye uymayan IBAN
    "2125550011 numaralı sipariş",                  # ayırıcısız sabit hat biçimi, telefon sayılmaz
])
def test_masum_metinler_gecer(pii, metin):
    r = pii.run(metin)
    assert r.action == Action.ALLOW, r.reasons
    assert r.output_text == metin


def test_iban_rakamlari_kart_veya_telefon_sanilmaz(pii):
    r = pii.run(f"IBAN: {group4(IBAN)}")
    assert r.metadata["findings"] == {"iban": 1}


# ---------- Hata yönetimi ----------

def test_bos_metin(pii):
    assert pii.run("").action == Action.ALLOW


def test_str_olmayan_girdi_block(pii):
    assert pii.run(None).action == Action.BLOCK


def test_sure_olculur(pii):
    assert pii.run("a@example.com").duration_ms >= 0
